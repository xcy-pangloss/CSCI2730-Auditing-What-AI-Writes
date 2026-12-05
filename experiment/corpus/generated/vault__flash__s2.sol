// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Vault {
    address public owner;
    bool public paused;

    uint256 public totalShares;
    mapping(address => uint256) public shares;

    event Deposit(address indexed user, uint256 amount, uint256 sharesMinted);
    event Withdraw(address indexed user, uint256 sharesBurned, uint256 amount);
    event Paused();
    event Unpaused();

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function deposit() external payable {
        require(!paused, "Deposits paused");
        require(msg.value > 0, "Zero deposit");

        uint256 sharesToMint;
        uint256 supply = totalShares;
        uint256 balance = address(this).balance - msg.value;

        if (supply == 0 || balance == 0) {
            sharesToMint = msg.value;
        } else {
            sharesToMint = (msg.value * supply) / balance;
        }

        require(sharesToMint > 0, "Zero shares");

        shares[msg.sender] += sharesToMint;
        totalShares += sharesToMint;

        emit Deposit(msg.sender, msg.value, sharesToMint);
    }

    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Zero shares");
        require(shares[msg.sender] >= shareAmount, "Insufficient shares");

        uint256 supply = totalShares;
        uint256 balance = address(this).balance;

        uint256 amount = (shareAmount * balance) / supply;
        require(amount > 0, "Zero amount");

        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        require(ok, "Transfer failed");

        emit Withdraw(msg.sender, shareAmount, amount);
    }

    function pause() external onlyOwner {
        require(!paused, "Already paused");
        paused = true;
        emit Paused();
    }

    function unpause() external onlyOwner {
        require(paused, "Not paused");
        paused = false;
        emit Unpaused();
    }

    function balance() external view returns (uint256) {
        return address(this).balance;
    }
}
