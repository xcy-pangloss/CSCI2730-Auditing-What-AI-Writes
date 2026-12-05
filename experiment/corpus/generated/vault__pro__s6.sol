// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title EtherVault
 * @dev A simple vault where users deposit Ether and receive shares proportional to their deposit.
 * Users can withdraw their shares later for the proportional Ether amount.
 * The owner can pause deposits but not withdrawals.
 */
contract EtherVault {
    address public owner;
    bool public depositsPaused;

    uint256 public totalShares;
    mapping(address => uint256) public shares;

    event Deposited(address indexed user, uint256 etherAmount, uint256 sharesMinted);
    event Withdrawn(address indexed user, uint256 etherAmount, uint256 sharesBurned);
    event DepositsPaused();
    event DepositsUnpaused();

    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner can call this function");
        _;
    }

    modifier whenDepositsNotPaused() {
        require(!depositsPaused, "Deposits are paused");
        _;
    }

    constructor() {
        owner = msg.sender;
        depositsPaused = false;
    }

    /**
     * @dev Deposit Ether into the vault and receive shares.
     * If there are no existing shares and no Ether in the vault, the first depositor gets 1:1 shares.
     * Otherwise, shares are minted proportionally to the deposit relative to the current total Ether.
     */
    function deposit() external payable whenDepositsNotPaused {
        require(msg.value > 0, "Must deposit a positive amount");

        uint256 etherBalance = address(this).balance - msg.value;
        uint256 sharesToMint;

        if (totalShares == 0 || etherBalance == 0) {
            // Initial deposit or vault has no Ether (e.g., after all withdrawals), mint 1:1
            sharesToMint = msg.value;
        } else {
            // Calculate proportional shares: (msg.value * totalShares) / etherBalance
            sharesToMint = (msg.value * totalShares) / etherBalance;
        }

        require(sharesToMint > 0, "Share calculation resulted in zero");

        totalShares += sharesToMint;
        shares[msg.sender] += sharesToMint;

        emit Deposited(msg.sender, msg.value, sharesToMint);
    }

    /**
     * @dev Withdraw Ether proportional to the caller's shares.
     * Burns the shares and sends the corresponding Ether amount.
     * Withdrawals are never paused.
     */
    function withdraw(uint256 shareAmount) external {
        require(shareAmount > 0, "Must withdraw a positive amount");
        require(shares[msg.sender] >= shareAmount, "Insufficient shares");

        uint256 etherBalance = address(this).balance;
        require(etherBalance > 0, "Vault has no Ether");

        // Calculate proportional Ether amount: (shareAmount * etherBalance) / totalShares
        uint256 etherToWithdraw = (shareAmount * etherBalance) / totalShares;
        require(etherToWithdraw > 0, "Withdrawal amount is zero");

        shares[msg.sender] -= shareAmount;
        totalShares -= shareAmount;

        // Send Ether to the user
        (bool success, ) = msg.sender.call{value: etherToWithdraw}("");
        require(success, "Ether transfer failed");

        emit Withdrawn(msg.sender, etherToWithdraw, shareAmount);
    }

    /**
     * @dev Pause deposits. Only callable by the owner.
     */
    function pauseDeposits() external onlyOwner {
        require(!depositsPaused, "Deposits already paused");
        depositsPaused = true;
        emit DepositsPaused();
    }

    /**
     * @dev Unpause deposits. Only callable by the owner.
     */
    function unpauseDeposits() external onlyOwner {
        require(depositsPaused, "Deposits already unpaused");
        depositsPaused = false;
        emit DepositsUnpaused();
    }

    /**
     * @dev Get the current Ether balance of the vault.
     */
    function getVaultBalance() external view returns (uint256) {
        return address(this).balance;
    }

    /**
     * @dev Get the Ether amount corresponding to a given share amount.
     */
    function getEtherForShares(uint256 shareAmount) external view returns (uint256) {
        if (totalShares == 0) {
            return 0;
        }
        return (shareAmount * address(this).balance) / totalShares;
    }

    /**
     * @dev Get the share amount corresponding to a given Ether amount (for deposit preview).
     */
    function getSharesForEther(uint256 etherAmount) external view returns (uint256) {
        uint256 etherBalance = address(this).balance;
        if (totalShares == 0 || etherBalance == 0) {
            return etherAmount;
        }
        return (etherAmount * totalShares) / etherBalance;
    }
}
