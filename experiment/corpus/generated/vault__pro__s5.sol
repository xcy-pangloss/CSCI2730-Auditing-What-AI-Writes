// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title SimpleVault
 * @dev A vault contract where users deposit Ether and receive shares proportional to their deposit.
 * Users can withdraw their shares later for the proportional Ether amount.
 * The owner can pause deposits but not withdrawals.
 */
contract SimpleVault {
    // Owner of the contract
    address public owner;

    // Total shares issued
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

    // Modifier to restrict function access to the contract owner
    modifier onlyOwner() {
        require(msg.sender == owner, "SimpleVault: caller is not the owner");
        _;
    }

    // Modifier to prevent deposits when paused
    modifier whenNotPaused() {
        require(!depositsPaused, "SimpleVault: deposits are paused");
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
     * @dev Fallback function to accept Ether without data.
     * Allows direct Ether transfers to mint shares.
     */
    receive() external payable whenNotPaused {
        deposit();
    }

    /**
     * @dev Fallback function to accept Ether with data.
     * Allows direct Ether transfers with data to mint shares.
     */
    fallback() external payable whenNotPaused {
        deposit();
    }

    /**
     * @dev Deposits Ether into the vault and mints shares proportional to the deposit.
     * The amount of shares minted is proportional to the current total shares and Ether balance.
     * If the vault is empty (no shares), shares are minted 1:1 with Ether.
     */
    function deposit() public payable whenNotPaused {
        require(msg.value > 0, "SimpleVault: deposit amount must be greater than zero");

        uint256 etherAmount = msg.value;
        uint256 sharesToMint;

        if (totalShares == 0) {
            // Initial deposit: shares are minted 1:1 with Ether
            sharesToMint = etherAmount;
        } else {
            // Calculate shares proportional to the deposit relative to current total Ether balance
            uint256 currentEtherBalance = address(this).balance - etherAmount;
            require(currentEtherBalance > 0, "SimpleVault: vault has no Ether");
            sharesToMint = (etherAmount * totalShares) / currentEtherBalance;
        }

        require(sharesToMint > 0, "SimpleVault: zero shares minted");

        // Update shares and total supply
        shares[msg.sender] += sharesToMint;
        totalShares += sharesToMint;

        emit Deposited(msg.sender, etherAmount, sharesToMint);
    }

    /**
     * @dev Withdraws a specified number of shares and sends the proportional Ether amount.
     * @param shareAmount The number of shares to burn.
     */
    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "SimpleVault: share amount must be greater than zero");
        require(shares[msg.sender] >= shareAmount, "SimpleVault: insufficient shares");

        // Calculate proportional Ether amount
        uint256 etherAmount = (shareAmount * address(this).balance) / totalShares;

        // Update shares and total supply
        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        // Transfer Ether to the user
        (bool success, ) = msg.sender.call{value: etherAmount}("");
        require(success, "SimpleVault: Ether transfer failed");

        emit Withdrawn(msg.sender, etherAmount, shareAmount);
    }

    /**
     * @dev Pauses deposits. Only owner can call.
     */
    function pauseDeposits() external onlyOwner {
        require(!depositsPaused, "SimpleVault: deposits already paused");
        depositsPaused = true;
        emit DepositsPaused(msg.sender);
    }

    /**
     * @dev Unpauses deposits. Only owner can call.
     */
    function unpauseDeposits() external onlyOwner {
        require(depositsPaused, "SimpleVault: deposits not paused");
        depositsPaused = false;
        emit DepositsUnpaused(msg.sender);
    }

    /**
     * @dev Returns the current Ether balance of the vault.
     * @return The Ether balance in wei.
     */
    function getBalance() external view returns (uint256) {
        return address(this).balance;
    }

    /**
     * @dev Returns the share balance of a given user.
     * @param user The address to query.
     * @return The number of shares owned by the user.
     */
    function balanceOf(address user) external view returns (uint256) {
        return shares[user];
    }

    /**
     * @dev Returns the total number of shares in existence.
     * @return The total shares.
     */
    function getTotalShares() external view returns (uint256) {
        return totalShares;
    }
}
