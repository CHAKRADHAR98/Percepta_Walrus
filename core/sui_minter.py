from pathlib import Path
from pysui import SuiConfig, SyncClient
from pysui.sui.sui_txn import SyncTransaction
from pysui.sui.sui_types.scalars import SuiString, SuiU64
from pysui.sui.sui_types.address import SuiAddress

class SuiMinter:
    def __init__(self, config):
        self.config = config
        try:
            self.cfg = SuiConfig.user_config()
        except Exception:
            self.cfg = SuiConfig.default_config()
        self.client = SyncClient(self.cfg)
    
    def list_dataset(self, name, blob_id, price, quality_score, description, listing_scope_id):
        print(f"\n⛓️  SUI MARKETPLACE: Listing Dataset...")
        try:
            tx = SyncTransaction(client=self.client)
            target = f"{self.config.SUI_PACKAGE_ID}::marketplace::list_data"
            
            arguments = [
                SuiString(name),
                SuiString(blob_id),
                SuiU64(int(price)),
                SuiU64(int(quality_score)),
                SuiString(description)
            ]
            
            tx.move_call(target=target, arguments=arguments)
            
            # Execute and request object changes
            result = tx.execute(
                gas_budget="100000000",
                options={"showEffects": True, "showObjectChanges": True}
            )
            
            if result.is_ok():
                print(f"✅ DATASET LISTED ON SUI! Digest: {result.result_data.digest}")
                
                # Find the created DataListing object ID
                if result.result_data.object_changes:
                    for change in result.result_data.object_changes:
                        if change.get('type') == 'created':
                            if 'DataListing' in change.get('objectType', ''):
                                listing_id = change.get('objectId')
                                print(f"   🏷️  Listing Object ID: {listing_id}")
                                return listing_id
                
                print("⚠️  Listing created but ID not found in logs.")
                return None
            else:
                print(f"❌ Listing Failed: {result.result_string}")
                return None
                
        except Exception as e:
            print(f"❌ Transaction Error: {e}")
            return None