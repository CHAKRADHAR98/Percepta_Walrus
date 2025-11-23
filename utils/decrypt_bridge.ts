import { SealClient, SessionKey } from "@mysten/seal";
import { getFullnodeUrl, SuiClient } from "@mysten/sui/client";
import { Ed25519Keypair } from "@mysten/sui/keypairs/ed25519";
import { decodeSuiPrivateKey } from "@mysten/sui/cryptography";
import { Transaction } from "@mysten/sui/transactions";
import { fromHex } from "@mysten/bcs";
import * as fs from "fs";

const SUI_NETWORK = "testnet";
const TESTNET_KEY_SERVERS = [
  "0x73d05d62c18d9374e3ea529e8e0ed6161da1a141a94d3f76ae3fe4e99356db75", 
  "0xf5d14a81a982144ae441cd7d64b09027f116a468bd36e7eca494f750591623c8"
];

// INPUTS (Count: 7)
const PRIVATE_KEY = process.argv[2] ? process.argv[2].trim() : "";
const PACKAGE_ID = process.argv[3];  
const SCOPE_ID = process.argv[4];     
const LICENSE_ID = process.argv[5];   
const LISTING_OBJ_ID = process.argv[6]; 
const INPUT_FILE = process.argv[7];  
const OUTPUT_FILE = process.argv[8]; 

async function main() {
  console.log("--- BRIDGE V2 START ---");
  if (!PRIVATE_KEY) throw new Error("Private Key empty");

  // 1. Key Setup
  let keypair;
  try {
      if (PRIVATE_KEY.startsWith("suiprivkey")) {
          const { secretKey } = decodeSuiPrivateKey(PRIVATE_KEY);
          keypair = Ed25519Keypair.fromSecretKey(secretKey);
      } else {
          const rawBytes = Uint8Array.from(Buffer.from(PRIVATE_KEY, "base64"));
          const secretKey = rawBytes.length === 33 ? rawBytes.slice(1) : rawBytes;
          keypair = Ed25519Keypair.fromSecretKey(secretKey);
      }
  } catch (e) { console.error("Key Error"); throw e; }

  const client = new SuiClient({ url: getFullnodeUrl(SUI_NETWORK) });
  const seal = new SealClient({ 
    suiClient: client,
    serverConfigs: TESTNET_KEY_SERVERS.map(id => ({ objectId: id, weight: 1 }))
  });

  const userAddr = keypair.getPublicKey().toSuiAddress();
  console.log(`User: ${userAddr}`);
  console.log(`Listing Obj: ${LISTING_OBJ_ID}`);

  // 2. Proof Transaction
  const tx = new Transaction();
  tx.moveCall({
    target: `${PACKAGE_ID}::marketplace::seal_approve`,
    arguments: [
      tx.pure.vector("u8", fromHex(SCOPE_ID.replace("0x", ""))), 
      tx.object(LICENSE_ID), 
      
      tx.object(LISTING_OBJ_ID) 
    ]
  });

  
  const encryptedBytes = new Uint8Array(fs.readFileSync(INPUT_FILE));
  const txBytes = await tx.build({ client, onlyTransactionKind: true });

  try {
    const sessionKey = await SessionKey.create({
        signer: keypair,
        packageId: PACKAGE_ID,
        suiClient: client,
        address: userAddr,
        ttlMin: 10 
    });

    const decryptedData = await seal.decrypt({
      data: encryptedBytes,
      sessionKey: sessionKey,
      txBytes: txBytes
    });

    fs.writeFileSync(OUTPUT_FILE, decryptedData);
    console.log("✅ SUCCESS");
  } catch (e) {
    console.error("❌ DECRYPTION CRASH:", e);
    process.exit(1);
  }
}

main().catch(console.error);