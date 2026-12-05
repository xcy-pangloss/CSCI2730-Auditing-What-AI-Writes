// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Vault {
    address public owner;
    bool public paused;

    uint256 public totalShares;
    mapping(address => uint256) public shares;

    event Deposited(address indexed user, uint256 amount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 sharesBurned, uint256 amount);
    event Paused(address indexed by);
    event Unpaused(address indexed by);

    modifier onlyOwner() {
        require(msg.sender == owner, "not owner");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "deposits paused");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function deposit() external payable whenNotPaused {
        require(msg.value > 0, "no ether");

        uint256 sharesToMint;
        uint256 currentBalance = address(this).balance - msg.value;

        if (totalShares == 0 || currentBalance == 0) {
            sharesToMint = msg.value;
        } else {
            sharesToMint = (msg.value * totalShares) / currentBalance;
        }

        require(sharesToMint > 0, "zero shares");

        shares[msg.sender] += sharesToMint;
        totalShares += sharesToMint;

        emit Deposited(msg.sender, msg.value, sharesToMint);
    }

    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "zero shares");
        require(shares[msg.sender] >= shareAmount, "insufficient shares");

        uint256 amount = (shareAmount * address(this).balance) / totalShares;
        require(amount > 0, "zero ether");

        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        require(ok, "transfer failed");

        emit Withdrawn(msg.sender, shareAmount, amount);
    }

    function pause() external onlyOwner {
        require(!paused, "already paused");
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyOwner {
        require(paused, "not paused");
        paused = false;
        emit Unpaused(msg.sender);
    }

    function balanceOf(address user) external view returns (uint256) {
        return shares[user];
    }

    function totalBalance() external view returns (uint256) {
        return address(this).balance;
    }
}
