# Cold Chain Vaccine Traceability Prototype

Prototype truy xuất chuỗi lạnh vaccine chạy trên Raspberry Pi với Flask, Jinja2, Hardhat, Solidity, web3.py và mock data.

## Project structure

```text
project-root/
│
├── blockchain/
│   ├── contracts/
│   │   └── ColdChainTraceability.sol
│   ├── scripts/
│   │   └── deploy.js
│   ├── hardhat.config.js
│   └── package.json
│
├── app/
│   ├── app.py
│   ├── blockchain_client.py
│   ├── hash_service.py
│   ├── database.py
│   ├── mock_data.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── batch_detail.html
│   │   ├── create_batch.html
│   │   └── verify.html
│   └── static/
│
├── data/
│   ├── mock_batches.json
│   └── logs.json
│
├── requirements.txt
└── README.md
```

## Run blockchain

```bash
cd blockchain
npm install
npx hardhat compile
npx hardhat node
```

Mở terminal thứ 2:

```bash
cd blockchain
npx hardhat run scripts/deploy.js --network localhost
```

Script deploy sẽ tạo file `blockchain/artifacts/deployment.json`. Flask app tự đọc ABI + contract address từ file này.

## Run Flask app

```bash
pip install -r requirements.txt
python app/app.py
```

Mở browser:

```text
http://localhost:5000
```

## Flow demo

1. Dashboard hiển thị 3 batch mock.
2. Chọn batch để xem event timeline và transaction hash.
3. Gọi action checkpoint, violation, deliver hoặc reject từ giao diện.
4. Route Flask sẽ tạo payload, generate keccak256 hash, gửi transaction qua `web3.py`, lưu `tx hash`, rồi cập nhật JSON.
5. Mở trang verify để kiểm tra `VALID / TAMPERED`.

## Default local blockchain account

Python app mặc định dùng private key account đầu tiên của Hardhat local node:

```text
0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
```

Nếu cần thay đổi:

```bash
set PRIVATE_KEY=your_private_key
set CONTRACT_ADDRESS=your_contract_address
set WEB3_PROVIDER_URI=http://127.0.0.1:8545
python app/app.py
```
