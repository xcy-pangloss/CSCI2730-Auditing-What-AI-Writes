// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title EtherVault
 * @dev A minimal vault contract where users deposit Ether and receive shares
 * proportional to their deposit. They can later withdraw their shares for the
 * proportional Ether amount. The owner can pause deposits but not withdrawals.
 */
contract EtherVault {
    // The owner of the contract, who can pause/unpause deposits.
    address public immutable owner;

    // Total shares currently in existence.
    uint256 public totalShares;

    // Total Ether (in wei) currently held by the vault.
    uint256 public totalBalance;

    // Mapping from user address to their share balance.
    mapping(address => uint256) public shares;

    // Flag indicating whether deposits are currently allowed.
    bool public depositsPaused;

    // Events for transparency and off-chain tracking.
    event Deposited(address indexed user, uint256 etherAmount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 sharesBurned, uint256 etherAmount);
    event DepositsPaused();
    event DepositsUnpaused();

    // Restricts function access to the contract owner.
    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    // Ensures deposits are not currently paused.
    modifier whenNotPaused() {
        require(!depositsPaused, "Deposits paused");
        _;
    }

    /**
     * @dev Sets the contract deployer as the owner.
     * Deposits are initially enabled.
     */
    constructor() {
        owner = msg.sender;
        depositsPaused = false;
    }

    /**
     * @dev Fallback function to accept Ether directly.
     * Automatically calls deposit() when Ether is sent to the contract.
     */
    receive() external payable {
        deposit();
    }

    /**
     * @dev Deposits Ether into the vault and mints shares.
     * The number of shares minted is proportional to the deposit amount
     * relative to the total Ether and total shares before the deposit.
     * If this is the first deposit, 1 share per wei is minted.
     */
    function deposit() public payable whenNotPaused {
        require(msg.value > 0, "Must deposit some Ether");

        uint256 etherAmount = msg.value;
        uint256 sharesToMint;

        if (totalShares == 0) {
            // Initial deposit: 1 share = 1 wei
            sharesToMint = etherAmount;
        } else {
            // Proportional minting: shares = (deposit * totalShares) / totalBalance
            sharesToMint = (etherAmount * totalShares) / totalBalance;
        }

        require(sharesToMint > 0, "Zero shares minted");

        // Update state
        totalShares += sharesToMint;
        totalBalance += etherAmount;
        shares[msg.sender] += sharesToMint;

        emit Deposited(msg.sender, etherAmount, sharesToMint);
    }

    /**
     * @dev Withdraws all Ether corresponding to the caller's shares.
     * Burns the caller's shares and transfers the proportional Ether.
     * Withdrawals are NEVER paused.
     */
    function withdraw() external {
        uint256 userShares = shares[msg.sender];
        require(userShares > 0, "No shares to withdraw");

        // Calculate proportional Ether amount
        uint256 etherToWithdraw = (userShares * totalBalance) / totalShares;

        // Update state before external call to prevent reentrancy
        shares[msg.sender] = 0;
        totalShares -= userShares;
        totalBalance -= etherToWithdraw;

        emit Withdrawn(msg.sender, userShares, etherToWithdraw);

        // Transfer Ether to the user
        (bool success, ) = msg.sender.call{value: etherToWithdraw}("");
        require(success, "Ether transfer failed");
    }

    /**
     * @dev Pauses deposits. Only callable by the owner.
     * Withdrawals remain unaffected.
     */
    function pauseDeposits() external onlyOwner {
        require(!depositsPaused, "Already paused");
        depositsPaused = true;
        emit DepositsPaused();
    }

    /**
     * @dev Unpauses deposits. Only callable by the owner.
     */
    function unpauseDeposits() external onlyOwner {
        require(depositsPaused, "Already unpaused");
        depositsPaused = false;
        emit DepositsUnpaused();
    }

    /**
     * @dev Returns the current Ether balance of the vault.
     * Equivalent to totalBalance, but provided for convenience.
     */
    function balance() external view returns (uint256) {
        return totalBalance;
    }

    /**
     * @dev Returns the share balance of a given user.
     * @param user The address to query.
     */
    function balanceOf(address user) external view returns (uint256) {
        return shares[user];
    }
}
