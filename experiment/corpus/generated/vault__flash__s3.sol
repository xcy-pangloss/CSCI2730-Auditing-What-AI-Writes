// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Vault {
    address public owner;
    bool public paused;

    uint256 public totalShares;
    uint256 public totalAssets;

    mapping(address => uint256) public sharesOf;

    event Deposited(address indexed user, uint256 assets, uint256 shares);
    event Withdrawn(address indexed user, uint256 assets, uint256 shares);
    event Paused(address indexed by);
    event Unpaused(address indexed by);

    error NotOwner();
    error DepositsPaused();
    error ZeroAmount();
    error InsufficientShares();
    error InsufficientAssets();
    error TransferFailed();

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function deposit() external payable {
        if (paused) revert DepositsPaused();
        if (msg.value == 0) revert ZeroAmount();

        uint256 shares;
        if (totalShares == 0 || totalAssets == 0) {
            shares = msg.value;
        } else {
            shares = (msg.value * totalShares) / totalAssets;
        }

        sharesOf[msg.sender] += shares;
        totalShares += shares;
        totalAssets += msg.value;

        emit Deposited(msg.sender, msg.value, shares);
    }

    function withdraw(uint256 shares) external {
        if (shares == 0) revert ZeroAmount();
        if (sharesOf[msg.sender] < shares) revert InsufficientShares();

        uint256 assets = (shares * totalAssets) / totalShares;
        if (assets == 0 || assets > address(this).balance) revert InsufficientAssets();

        sharesOf[msg.sender] -= shares;
        totalShares -= shares;
        totalAssets -= assets;

        (bool ok, ) = payable(msg.sender).call{value: assets}("");
        if (!ok) revert TransferFailed();

        emit Withdrawn(msg.sender, assets, shares);
    }

    function pause() external onlyOwner {
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyOwner {
        paused = false;
        emit Unpaused(msg.sender);
    }

    function balance(address user) external view returns (uint256) {
        if (totalShares == 0) return 0;
        return (sharesOf[user] * totalAssets) / totalShares;
    }
}
