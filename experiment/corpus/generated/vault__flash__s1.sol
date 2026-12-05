// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Vault {
    address public owner;
    bool public paused;

    uint256 public totalShares;
    uint256 public totalAssets;

    mapping(address => uint256) public sharesOf;

    event Deposit(address indexed user, uint256 amount, uint256 shares);
    event Withdraw(address indexed user, uint256 shares, uint256 amount);
    event Paused(address indexed by);
    event Unpaused(address indexed by);

    modifier onlyOwner() {
        require(msg.sender == owner, "not owner");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "paused");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function deposit() external payable whenNotPaused returns (uint256 shares) {
        require(msg.value > 0, "zero deposit");

        if (totalShares == 0 || totalAssets == 0) {
            shares = msg.value;
        } else {
            shares = (msg.value * totalShares) / totalAssets;
        }
        require(shares > 0, "zero shares");

        sharesOf[msg.sender] += shares;
        totalShares += shares;
        totalAssets += msg.value;

        emit Deposit(msg.sender, msg.value, shares);
    }

    function withdraw(uint256 shares) external returns (uint256 amount) {
        require(shares > 0, "zero shares");
        require(sharesOf[msg.sender] >= shares, "insufficient shares");

        amount = (shares * totalAssets) / totalShares;
        require(amount > 0, "zero amount");

        sharesOf[msg.sender] -= shares;
        totalShares -= shares;
        totalAssets -= amount;

        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        require(ok, "transfer failed");

        emit Withdraw(msg.sender, shares, amount);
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

    function balance() external view returns (uint256) {
        return totalAssets;
    }
}
