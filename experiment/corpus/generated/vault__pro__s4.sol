// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title EtherVault
 * @dev A simple vault where users deposit Ether and receive shares.
 * Shares are minted proportional to the deposit amount relative to the total Ether in the vault.
 * Users can later burn their shares to withdraw a proportional amount of Ether.
 * The owner can pause deposits, but withdrawals are always allowed.
 */
contract EtherVault {
    // Address of the contract owner
    address public immutable owner;

    // Total number of shares in existence
    uint256 public totalShares;

    // Mapping from user address to their share balance
    mapping(address => uint256) public shares;

    // Flag to control whether deposits are allowed
    bool public depositsPaused;

    // Events for transparency
    event Deposited(address indexed user, uint256 etherAmount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 sharesBurned, uint256 etherAmount);
    event DepositsPaused(address indexed owner);
    event DepositsUnpaused(address indexed owner);

    // Modifier to restrict function access to the owner
    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner can call this function");
        _;
    }

    // Modifier to check if deposits are currently allowed
    modifier whenNotPaused() {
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
     * @dev Fallback function to reject accidental Ether transfers without calldata.
     */
    receive() external payable {
        revert("Use deposit() to send Ether");
    }

    /**
     * @dev Fallback function to reject accidental Ether transfers with calldata.
     */
    fallback() external payable {
        revert("Use deposit() to send Ether");
    }

    /**
     * @dev Allows a user to deposit Ether and receive shares.
     * The number of shares minted is proportional to the deposit amount
     * relative to the total Ether held by the contract before the deposit.
     * If the vault has no shares yet, the first depositor receives shares equal to the deposit amount.
     */
    function deposit() external payable whenNotPaused {
        require(msg.value > 0, "Must deposit a positive amount");

        uint256 etherBalance = address(this).balance - msg.value;
        uint256 sharesToMint;

        if (totalShares == 0 || etherBalance == 0) {
            // Initial deposit or vault has no Ether (should not happen if totalShares > 0, but safe)
            sharesToMint = msg.value;
        } else {
            // Calculate shares proportionally: shares = (depositAmount * totalShares) / etherBalance
            sharesToMint = (msg.value * totalShares) / etherBalance;
        }

        require(sharesToMint > 0, "Share calculation resulted in zero shares");

        totalShares += sharesToMint;
        shares[msg.sender] += sharesToMint;

        emit Deposited(msg.sender, msg.value, sharesToMint);
    }

    /**
     * @dev Allows a user to withdraw a specific number of shares for the proportional Ether amount.
     * The Ether amount is calculated based on the current total Ether balance and total shares.
     * @param shareAmount The number of shares to burn.
     */
    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Must withdraw a positive amount");
        require(shares[msg.sender] >= shareAmount, "Insufficient share balance");

        uint256 etherBalance = address(this).balance;
        require(etherBalance > 0, "Vault has no Ether to withdraw");

        // Calculate proportional Ether amount: etherAmount = (shareAmount * etherBalance) / totalShares
        uint256 etherAmount = (shareAmount * etherBalance) / totalShares;
        require(etherAmount > 0, "Withdrawal amount is zero");

        // Update state before external call to prevent reentrancy
        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        // Transfer Ether to the user
        (bool success, ) = msg.sender.call{value: etherAmount}("");
        require(success, "Ether transfer failed");

        emit Withdrawn(msg.sender, shareAmount, etherAmount);
    }

    /**
     * @dev Allows the owner to pause deposits.
     */
    function pause() external onlyOwner {
        require(!depositsPaused, "Deposits are already paused");
        depositsPaused = true;
        emit DepositsPaused(msg.sender);
    }

    /**
     * @dev Allows the owner to unpause deposits.
     */
    function unpause() external onlyOwner {
        require(depositsPaused, "Deposits are not paused");
        depositsPaused = false;
        emit DepositsUnpaused(msg.sender);
    }

    /**
     * @dev Returns the current Ether balance of the vault.
     * @return The total Ether held by the contract.
     */
    function balance() external view returns (uint256) {
        return address(this).balance;
    }
}
