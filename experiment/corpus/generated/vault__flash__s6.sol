// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Vault {
    address public owner;
    bool public paused;

    uint256 public totalShares;
    uint256 public totalDeposits;

    mapping(address => uint256) public shares;

    event Deposited(address indexed user, uint256 amount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 sharesBurned, uint256 amountWithdrawn);
    event Paused(address indexed by);
    event Unpaused(address indexed by);

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "Paused");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function deposit() external payable whenNotPaused {
        require(msg.value > 0, "Zero deposit");

        uint256 sharesToMint;
        if (totalShares == 0) {
            sharesToMint = msg.value;
        } else {
            sharesToMint = (msg.value * totalShares) / totalDeposits;
        }

        require(sharesToMint > 0, "Zero shares");

        shares[msg.sender] += sharesToMint;
        totalShares += sharesToMint;
        totalDeposits += msg.value;

        emit Deposited(msg.sender, msg.value, sharesToMint);
    }

    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Zero shares");
        require(shares[msg.sender] >= shareAmount, "Insufficient shares");

        uint256 amountToWithdraw = (shareAmount * totalDeposits) / totalShares;
        require(amountToWithdraw > 0, "Zero amount");

        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;
        totalDeposits -= amountToWithdraw;

        (bool success, ) = payable(msg.sender).call{value: amountToWithdraw}("");
        require(success, "Transfer failed");

        emit Withdrawn(msg.sender, shareAmount, amountToWithdraw);
    }

    function pause() external onlyOwner {
        require(!paused, "Already paused");
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyOwner {
        require(paused, "Not paused");
        paused = false;
        emit Unpaused(msg.sender);
    }

    function balanceOf(address user) external view returns (uint256) {
        if (totalShares == 0) return 0;
        return (shares[user] * totalDeposits) / totalShares;
    }

    function shareBalanceOf(address user) external view returns (uint256) {
        return shares[user];
    }
}
