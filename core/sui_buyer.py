from pathlib import Path
import time
import json
from pysui import SuiConfig, SyncClient
from pysui.sui.sui_txn import SyncTransaction
from pysui.sui.sui_types.scalars import SuiString, SuiU64, ObjectID
from pysui.sui.sui_types.address import SuiAddress
from pysui.sui.sui_builders.get_builders import GetObjectsOwnedByAddress 

class SuiBuyer:
    def __init__(self, config):
        self.config = config
        try:
            self.cfg = SuiConfig.user_config()
        except Exception:
            self.cfg = SuiConfig.default_config()
            
        self.client = SyncClient(self.cfg)

    def buy_license(self, listing_id, price_mist):
        print(f"💰 Initiating Purchase for {listing_id}...")
        try:
            tx = SyncTransaction(client=self.client)
            
            # 1. Split Coin for Payment
            payment_coin = tx.split_coin(coin=tx.gas, amounts=[int(price_mist)])
            
            # 2. Call Move Function
            target = f"{self.config.SUI_PACKAGE_ID}::marketplace::buy_access"
            
            tx.move_call(
                target=target,
                arguments=[
                    ObjectID(listing_id), 
                    payment_coin
                ]
            )
            
            # 3. Execute
            result = tx.execute(
                gas_budget="100000000",
                options={
                    "showEffects": True,
                    "showObjectChanges": True,
                    "showEvents": True,
                    "showInput": True
                }
            )
            
            if result.is_ok():
                data = result.result_data
                status = data.effects.status
                
                if status.status != 'success':
                    print(f"❌ TRANSACTION FAILED ON-CHAIN!")
                    print(f"   Status: {status.status}")
                    print(f"   Error: {status.error}")
                    return None
                
                print(f"✅ Purchase Executed! Tx: {data.digest}")
                
                # 4. Find License
                changes = data.object_changes
                if changes:
                    print(f"   🔍 Parsing {len(changes)} object changes...")
                    for change in changes:
                        c_type = change.get('type') if isinstance(change, dict) else getattr(change, 'type', '')
                        if c_type == 'created':
                            o_type = change.get('objectType') if isinstance(change, dict) else getattr(change, 'objectType', '')
                            o_id = change.get('objectId') if isinstance(change, dict) else getattr(change, 'objectId', '')
                            
                            print(f"      - Created: {o_type}")
                            if 'License' in str(o_type):
                                print(f"   🔑 Found License ID: {o_id}")
                                return o_id
                
                print("⚠️  License not in logs. Trying Fallback...")
                return self._fetch_license_fallback()
                
            else:
                print(f"❌ Purchase Request Failed: {result.result_string}")
                return None
                
        except Exception as e:
            print(f"❌ Transaction Error: {e}")
            import traceback
            traceback.print_exc()
            return None

    def _fetch_license_fallback(self):
        max_retries = 5
        address = self.cfg.active_address
        struct_type = f"{self.config.SUI_PACKAGE_ID}::marketplace::License"
        
        print(f"   🔄 Fetching objects of type: {struct_type}")
        
        for i in range(max_retries):
            try:
                builder = GetObjectsOwnedByAddress(
                    address=address,
                    query={
                        "filter": {"StructType": struct_type},
                        "options": {"showContent": True}
                    }
                )
                
                result = self.client.execute(builder)
                if result.is_ok():
                    data = result.result_data.data
                    if data and len(data) > 0:
                        license_id = data[0].object_id
                        print(f"   ✅ Fallback Success: Found License {license_id}")
                        return license_id
                
                print(f"   ⏳ Retry {i+1}/{max_retries}: Indexing...")
                time.sleep(2)
                
            except Exception as e:
                print(f"   ❌ Fallback Error: {e}")
                time.sleep(2)
                
        return None

    def get_private_key(self):
        """Helper to get the Bech32/Base64 private key string for the active address"""
        try:
            
            active_kp = self.cfg.keypair_for_address(self.cfg.active_address)
            
            return active_kp.serialize()
        except Exception as e:
            print(f"⚠️  Could not fetch active keypair: {e}")
            
            if self.cfg.keystrings:
                return self.cfg.keystrings[0].strip()
            return None