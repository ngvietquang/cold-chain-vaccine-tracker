const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  const [deployer] = await hre.ethers.getSigners();
  console.log(`Deploying with account: ${deployer.address}`);

  const factory = await hre.ethers.getContractFactory("ColdChainTraceability");
  const contract = await factory.deploy();
  await contract.waitForDeployment();

  const address = await contract.getAddress();
  console.log(`ColdChainTraceability deployed to: ${address}`);

  const artifactPath = path.join(
    __dirname,
    "..",
    "artifacts",
    "contracts",
    "ColdChainTraceability.sol",
    "ColdChainTraceability.json"
  );
  const deploymentPath = path.join(__dirname, "..", "artifacts", "deployment.json");

  const artifact = JSON.parse(fs.readFileSync(artifactPath, "utf8"));
  const deployment = {
    contractName: "ColdChainTraceability",
    address,
    deployer: deployer.address,
    deployedAt: new Date().toISOString(),
    network: hre.network.name,
    abi: artifact.abi
  };

  fs.mkdirSync(path.dirname(deploymentPath), { recursive: true });
  fs.writeFileSync(deploymentPath, JSON.stringify(deployment, null, 2), "utf8");

  console.log(`Deployment metadata saved to: ${deploymentPath}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
