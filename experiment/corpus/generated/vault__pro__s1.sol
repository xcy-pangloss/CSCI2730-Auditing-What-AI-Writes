// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title EtherVault
 * @dev A simple vault that accepts Ether deposits and mints shares.
 * Users can withdraw their proportional Ether share at any time.
 * The owner can pause deposits, but withdrawals are always allowed.
 */
contract EtherVault {
    // The owner of the contract
    address public immutable owner;

    // Total shares currently in existence
    uint256 public totalShares;

    // Mapping from user address to their share balance
    mapping(address => uint256) public shares;

    // Flag indicating whether deposits are paused
    bool public depositsPaused;

    // Events
    event Deposited(address indexed user, uint256 etherAmount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 etherAmount, uint256 sharesBurned);
    event DepositsPaused(address indexed owner);
    event DepositsUnpaused(address indexed owner);

    // Modifiers
    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner can call this function");
        _;
    }

    modifier whenDepositsNotPaused() {
        require(!depositsPaused, "Deposits are paused");
        _;
    }

    /**
     * @dev Sets the contract deployer as the owner.
     */
    constructor() {
        owner = msg.sender;
        depositsPaused = false;
    }

    /**
     * @dev Fallback function to receive Ether. Reverts to prevent accidental direct transfers.
     */
    receive() external payable {
        revert("Use deposit() to send Ether");
    }

    /**
     * @dev Fallback function for calls with data. Reverts to prevent accidental direct transfers.
     */
    fallback() external payable {
        revert("Use deposit() to send Ether");
    }

    /**
     * @dev Deposits Ether into the vault and mints shares.
     * The number of shares minted is proportional to the deposit amount relative to the current total Ether balance.
     * If there are no shares yet, shares minted equals the deposit amount (1:1).
     */
    function deposit() external payable whenDepositsNotPaused {
        require(msg.value > 0, "Must deposit some Ether");

        uint256 etherBalance = address(this).balance - msg.value; // Balance before deposit
        uint256 sharesToMint;

        if (totalShares == 0 || etherBalance == 0) {
            // Initial deposit or no Ether in vault (should not happen if totalShares > 0)
            sharesToMint = msg.value;
        } else {
            // Calculate proportional shares: (depositAmount * totalShares) / etherBalanceBefore
            sharesToMint = (msg.value * totalShares) / etherBalance;
        }

        require(sharesToMint > 0, "Calculated shares must be greater than zero");

        totalShares += sharesToMint;
        shares[msg.sender] += sharesToMint;

        emit Deposited(msg.sender, msg.value, sharesToMint);
    }

    /**
     * @dev Withdraws a specified number of shares for the proportional amount of Ether.
     * @param shareAmount The number of shares to burn in exchange for Ether.
     */
    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Must withdraw at least one share");
        require(shares[msg.sender] >= shareAmount, "Insufficient shares");

        uint256 etherBalance = address(this).balance;
        require(etherBalance > 0, "No Ether in vault");

        // Calculate proportional Ether amount: (shareAmount * etherBalance) / totalShares
        uint256 etherToWithdraw = (shareAmount * etherBalance) / totalShares;

        // Ensure the calculated amount is not zero to avoid burning shares for nothing
        require(etherToWithdraw > 0, "Calculated Ether amount is zero");

        // Update state before external call to prevent reentrancy
        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        // Transfer Ether to the user
        (bool success, ) = msg.sender.call{value: etherToWithdraw}("");
        require(success, "Ether transfer failed");

        emit Withdrawn(msg.sender, etherToWithdraw, shareAmount);
    }

    /**
     * @dev Pauses deposits. Only callable by the owner.
     */
    function pauseDeposits() external onlyOwner {
        require(!depositsPaused, "Deposits already paused");
        depositsPaused = true;
        emit DepositsPaused(owner);
    }

    /**
     * @dev Unpauses deposits. Only callable by the owner.
     */
    function unpauseDeposits() external onlyOwner {
        require(depositsPaused, "Deposits are not paused");
        depositsPaused = false;
        emit DepositsUnpaused(owner);
    }

    /**
     * @dev Returns the current Ether balance held by the vault.
     * @return The contract's Ether balance in wei.
     */
    function getVaultBalance() external view returns (uint256) {
        return address(this).balance;
    }

    /**
     * @dev Returns the Ether value equivalent to a given number of shares.
     * @param shareAmount The number of shares to query.
     * @return The proportional Ether amount in wei.
     */
    function getEtherForShares(uint256 shareAmount) external view returns (uint256) {
        if (totalShares == 0 || shareAmount == 0) {
            return 0;
        }
        return (shareAmount * address(this).balance) / totalShares;
    }
}
