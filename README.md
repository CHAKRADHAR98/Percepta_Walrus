# ⌖ **PERCEPTA**
### **The Privacy-First Marketplace for Embodied AI**  
**Walrus Haulout Hackathon Submission | Track: Data Economy & Marketplaces**

Percepta is a decentralized pipeline that transforms raw human-robot interaction video into high-value, privacy-preserved training data for Embodied AI.  
By combining **Seal (Privacy)**, **Walrus (Storage)**, and **Sui (Commerce)**, Percepta enables a trustless data economy where robot operators can **monetize their motion data without giving it away**.

---

## 🧩 Why Percepta?

Training robots requires massive amounts of human motion data, but today:

- **No Privacy** — uploading motion datasets exposes proprietary behavior  
- **No Ownership** — once data is downloaded, the creator loses all control  
- **High Cost** — storing terabytes of raw motion logs on-chain is impossible  

Percepta solves this by creating a **“Glass Safe”**: data is visible for purchase but stays encrypted until the buyer owns a license.

---

## 🔐 Our Solution

Percepta turns videos → 3D robot-usable trajectories → encrypted blobs → on-chain listings.

1. **Perceive** – Extract 3D bimanual hand trajectories using MediaPipe  
2. **Encrypt** – Apply Seal Protocol Threshold Encryption (client-side)  
3. **Store** – Upload encrypted blob to Walrus  
4. **Sell** – Mint a License NFT on Sui. Only the license holder can decrypt  

This unlocks a new type of robotic data marketplace — **private, decentralized, enforceable on-chain**.

---

# 🏗️ Architecture
![Alt text](assets/image.png)


The pipeline spans **Python (AI/ML)** → **TypeScript (Seal SDK)** → **Move (Sui Smart Contracts)**.


## ⚡ Key Features

### **1. AI-Driven Perception Layer**
- Bimanual Hand Tracking (21 landmarks per hand, MediaPipe)
- Camera → Robot workspace coordinate mapping
- Automated quality scoring to filter unusable trajectories

### **2. Seal Protocol (Privacy Layer)**
- Threshold Encryption (client-side)
- Ownership validation on Sui before key release
- Keys fragmented across Seal nodes (not centralized)

### **3. Walrus Storage**
- Blob-based storage for `.zip` datasets
- Decentralized + cost-effective
- Zero-knowledge: encrypted content cannot be read by nodes

---

## 🚀 Installation

### **Prerequisites**
- Python 3.10+
- Node.js & NPM
- Sui CLI (Testnet configured)

---

## **Setup Instructions**

### **1. Clone Repository**
```bash
git clone https://github.com/CHAKRADHAR98/Percepta_Walrus.git
cd Percepta_Walrus
```

### **2. Install Python Dependencies**
``` bash
pip install -r requirements.txt
```

### **3. Install Node Dependencies**
```bash
npm install @mysten/seal @mysten/sui typescript ts-node
```

### **4. Configure Sui Wallet**
```bash
sui client active-address
```

## **🎮 Usage Guide**
### **Role 1 — Data Seller (Producer)**

Use the interactive CLI:

```bash
python main.py --interactive
```


**Flow: -->**

- Select video

- Select task category (e.g., “Household Chores”)

- Pipeline executes:

- Hand Tracking

- Dataset Packaging

- Seal Encryption

- Walrus Upload

- Sui Listing


### **Role 2 — Data Buyer (Consumer)**

Launch the dashboard:

```
streamlit run app.py
```


Steps:

- Browse GLOBAL LEDGER

- Click CLAIM LICENSE to buy

- Go to MY DOWNLOADS

- Click 🔐 DECRYPT to:

- Prove ownership to Seal

- Retrieve key

- Download decrypted dataset

### **📜 Smart Contract: Sui Move**
Testnet Package ID
```0x7c61aab6c433914f33dad40b2cd642d429884b9499201c96494c112666d4df2c```

## **Contract Overview**

```
list_data — Creates shared DataListing object

buy_access — Processes payment + mints License

seal_approve — Read-only function Seal uses to check if a user owns a valid License

Only a valid License NFT unlocks the dataset.
```

## **🧭 Roadmap**

[ ] Seller dashboard

[ ] Batch dataset creation for robotics fleets

[ ] Unified Python ↔ TS ↔ Move SDK

[ ] Embedding-based dataset search


