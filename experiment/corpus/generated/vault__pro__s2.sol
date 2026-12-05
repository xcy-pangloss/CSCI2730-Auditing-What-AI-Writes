// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title SimpleVault
 * @dev A vault where users deposit ETH and receive shares proportional to their deposit.
 * Users can later withdraw ETH proportional to their shares.
 * The owner can pause deposits but not withdrawals.
 */
contract SimpleVault {
    // State variables
    address public owner;
    uint256 public totalShares;
    bool public depositsPaused;

    mapping(address => uint256) public shares;

    // Events
    event Deposited(address indexed user, uint256 ethAmount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 ethAmount, uint256 sharesBurned);
    event DepositsPaused();
    event DepositsUnpaused();

    // Modifiers
    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    modifier whenDepositsNotPaused() {
        require(!depositsPaused, "Deposits are paused");
        _;
    }

    /**
     * @dev Sets the deployer as the owner.
     */
    constructor() {
        owner = msg.sender;
    }

    /**
     * @dev Returns the total ETH balance held in the contract.
     * @return The contract's ETH balance in wei.
     */
    function balance() public view returns (uint256) {
        return address(this).balance;
    }

    /**
     * @dev Calculates the number of shares to mint for a given ETH deposit amount.
     * @param ethAmount The amount of ETH being deposited in wei.
     * @return The number of shares to mint.
     * If totalShares is 0, returns ethAmount (1:1 ratio).
     * Otherwise, returns ethAmount * totalShares / (currentBalance - ethAmount).
     */
    function _calculateShares(uint256 ethAmount) private view returns (uint256) {
        uint256 currentBalance = balance();
        if (totalShares == 0 || currentBalance == 0) {
            return ethAmount;
        }
        // currentBalance includes the newly sent ethAmount
        uint256 balanceBeforeDeposit = currentBalance - ethAmount;
        return (ethAmount * totalShares) / balanceBeforeDeposit;
    }

    /**
     * @dev Calculates the ETH amount to withdraw for a given number of shares.
     * @param shareAmount The number of shares to burn.
     * @return The amount of ETH to transfer in wei.
     * Returns 0 if totalShares is 0.
     */
    function _calculateEth(uint256 shareAmount) private view returns (uint256) {
        if (totalShares == 0) {
            return 0;
        }
        return (shareAmount * balance()) / totalShares;
    }

    /**
     * @dev Deposits ETH into the vault and mints shares proportional to the deposit.
     * The amount of ETH sent with the transaction is used as the deposit amount.
     * Emits a {Deposited} event.
     */
    function deposit() external payable whenDepositsNotPaused {
        require(msg.value > 0, "Must deposit some ETH");

        uint256 ethAmount = msg.value;
        uint256 sharesToMint = _calculateShares(ethAmount);

        require(sharesToMint > 0, "Zero shares minted");

        totalShares += sharesToMint;
        shares[msg.sender] += sharesToMint;

        emit Deposited(msg.sender, ethAmount, sharesToMint);
    }

    /**
     * @dev Withdraws ETH proportional to the caller's shares.
     * Burns the specified number of shares and transfers the corresponding ETH.
     * @param shareAmount The number of shares to burn and withdraw for.
     * Emits a {Withdrawn} event.
     */
    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Must withdraw some shares");
        require(shares[msg.sender] >= shareAmount, "Insufficient shares");

        uint256 ethToWithdraw = _calculateEth(shareAmount);
        require(ethToWithdraw > 0, "Zero ETH to withdraw");
        require(address(this).balance >= ethToWithdraw, "Insufficient contract balance");

        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        (bool success, ) = msg.sender.call{value: ethToWithdraw}("");
        require(success, "ETH transfer failed");

        emit Withdrawn(msg.sender, ethToWithdraw, shareAmount);
    }

    /**
     * @dev Pauses deposits. Only callable by the owner.
     * Emits a {DepositsPaused} event.
     */
    function pause() external onlyOwner {
        require(!depositsPaused, "Already paused");
        depositsPaused = true;
        emit DepositsPaused();
    }

    /**
     * @dev Unpauses deposits. Only callable by the owner.
     * Emits a {DepositsUnpaused} event.
     */
    function unpause() external onlyOwner {
        require(depositsPaused, "Already unpaused");
        depositsPaused = false;
        emit DepositsUnpaused();
    }

    // Fallback function to receive plain ETH transfers.
    // This will allow the contract to receive ETH without minting shares,
    // which increases the value of existing shares.
    receive() external payable {}
}
