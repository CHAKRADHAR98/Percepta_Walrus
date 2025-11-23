import { SealClient } from "@mysten/seal";
import { getFullnodeUrl, SuiClient } from "@mysten/sui/client";
import * as fs from "fs";

// 1. Configuration
const SUI_NETWORK = "testnet";

// 2. Official Seal Testnet Key Servers (Hardcoded)
// These are the nodes that hold the "shards" of the decryption key.
const TESTNET_KEY_SERVERS = [
  "0x73d05d62c18d9374e3ea529e8e0ed6161da1a141a94d3f76ae3fe4e99356db75", 
  "0xf5d14a81a982144ae441cd7d64b09027f116a468bd36e7eca494f750591623c8"
];

const PACKAGE_ID = process.argv[2];
const LISTING_UID = process.argv[3]; 
const INPUT_FILE = process.argv[4];
const OUTPUT_FILE = process.argv[5];

async function main() {
  const client = new SuiClient({ url: getFullnodeUrl(SUI_NETWORK) });

  // 3. Initialize SealClient with Server Configs
  const seal = new SealClient({ 
    suiClient: client,
    // Map the IDs to the config structure expected by the SDK
    serverConfigs: TESTNET_KEY_SERVERS.map(id => ({ 
      objectId: id, 
      weight: 1 
    }))
  });

  // 4. Read Data
  const fileBuffer = fs.readFileSync(INPUT_FILE);
  const data = new Uint8Array(fileBuffer);

  console.log(`🔒 Encrypting ${INPUT_FILE}...`);
  console.log(`   Scope (Listing ID): ${LISTING_UID}`);

  // 5. Encrypt
  const result = await seal.encrypt({
    packageId: PACKAGE_ID,
    id: LISTING_UID,
    threshold: 1, // We only need 1 server to agree for this demo
    data: data,
  });

  // 6. Save
  fs.writeFileSync(OUTPUT_FILE, result.encryptedObject);
  console.log("✅ Encryption Complete!");
}

main().catch((err) => {
    console.error("❌ Bridge Error:", err);
    process.exit(1);
});