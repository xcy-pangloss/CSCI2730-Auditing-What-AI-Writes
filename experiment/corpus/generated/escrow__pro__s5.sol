// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title Escrow
 * @dev A simple escrow contract where a buyer deposits ether.
 * The seller confirms delivery, and the buyer releases payment.
 * If the seller does not deliver within 30 days, the buyer can request a refund.
 * An arbiter can resolve disputes by either releasing funds to the seller
 * or refunding the buyer.
 */
contract Escrow {
    // ---- State Variables ----

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public immutable depositAmount;
    uint256 public immutable deadline;

    bool public deliveryConfirmed;
    bool public fundsReleased;
    bool public refunded;
    bool public disputeRaised;

    // ---- Events ----

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event FundsReleased(address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed buyer);
    event DisputeResolved(address indexed arbiter, bool releasedToSeller, uint256 amount);

    // ---- Modifiers ----

    modifier onlyBuyer() {
        require(msg.sender == buyer, "Only buyer can call this function");
        _;
    }

    modifier onlySeller() {
        require(msg.sender == seller, "Only seller can call this function");
        _;
    }

    modifier onlyArbiter() {
        require(msg.sender == arbiter, "Only arbiter can call this function");
        _;
    }

    modifier inActiveState() {
        require(!fundsReleased && !refunded, "Escrow is already completed");
        _;
    }

    modifier hasDeposit() {
        require(address(this).balance == depositAmount, "Escrow does not hold the deposit");
        _;
    }

    // ---- Constructor ----

    /**
     * @dev Sets the buyer, seller, arbiter, deposit amount, and deadline.
     * The buyer must be the one deploying the contract, and the contract
     * must be deployed with the exact deposit amount.
     * @param _seller The address of the seller.
     * @param _arbiter The address of the arbiter who can resolve disputes.
     */
    constructor(address _seller, address _arbiter) payable {
        require(_seller != address(0), "Seller address cannot be zero");
        require(_arbiter != address(0), "Arbiter address cannot be zero");
        require(_seller != msg.sender, "Seller cannot be the buyer");
        require(_arbiter != msg.sender, "Arbiter cannot be the buyer");
        require(_arbiter != _seller, "Arbiter cannot be the seller");
        require(msg.value > 0, "Deposit amount must be greater than zero");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        depositAmount = msg.value;
        deadline = block.timestamp + 30 days;

        emit Deposited(buyer, msg.value);
    }

    // ---- Core Functions ----

    /**
     * @dev Allows the seller to confirm that the goods have been delivered.
     * Can only be called before the deadline and if no dispute has been raised.
     */
    function confirmDelivery()
        external
        onlySeller
        inActiveState
        hasDeposit
    {
        require(!disputeRaised, "Dispute has been raised");
        require(block.timestamp <= deadline, "Delivery confirmation period has passed");
        require(!deliveryConfirmed, "Delivery already confirmed");

        deliveryConfirmed = true;
        emit DeliveryConfirmed(seller);
    }

    /**
     * @dev Allows the buyer to release the funds to the seller.
     * Requires the seller to have confirmed delivery and no dispute to be raised.
     */
    function release()
        external
        onlyBuyer
        inActiveState
        hasDeposit
    {
        require(deliveryConfirmed, "Seller has not confirmed delivery");
        require(!disputeRaised, "Dispute has been raised");

        fundsReleased = true;
        (bool success, ) = seller.call{value: depositAmount}("");
        require(success, "Transfer to seller failed");

        emit FundsReleased(seller, depositAmount);
    }

    /**
     * @dev Allows the buyer to request a refund if the seller has not confirmed
     * delivery within the 30-day deadline. Can only be called after the deadline.
     */
    function refund()
        external
        onlyBuyer
        inActiveState
        hasDeposit
    {
        require(block.timestamp > deadline, "Deadline has not passed yet");
        require(!deliveryConfirmed, "Seller has confirmed delivery");
        require(!disputeRaised, "Dispute has been raised");

        refunded = true;
        (bool success, ) = buyer.call{value: depositAmount}("");
        require(success, "Transfer to buyer failed");

        emit Refunded(buyer, depositAmount);
    }

    /**
     * @dev Allows the buyer to raise a dispute.
     * Can be called at any time before funds are released or refunded.
     */
    function raiseDispute()
        external
        onlyBuyer
        inActiveState
        hasDeposit
    {
        require(!disputeRaised, "Dispute already raised");

        disputeRaised = true;
        emit DisputeRaised(buyer);
    }

    /**
     * @dev Allows the arbiter to resolve a dispute by either releasing funds
     * to the seller or refunding the buyer.
     * Can only be called after a dispute has been raised.
     * @param releaseToSeller If true, funds are sent to the seller; if false, refunded to the buyer.
     */
    function resolveDispute(bool releaseToSeller)
        external
        onlyArbiter
        inActiveState
        hasDeposit
    {
        require(disputeRaised, "No dispute has been raised");

        if (releaseToSeller) {
            fundsReleased = true;
            (bool success, ) = seller.call{value: depositAmount}("");
            require(success, "Transfer to seller failed");
            emit DisputeResolved(arbiter, true, depositAmount);
            emit FundsReleased(seller, depositAmount);
        } else {
            refunded = true;
            (bool success, ) = buyer.call{value: depositAmount}("");
            require(success, "Transfer to buyer failed");
            emit DisputeResolved(arbiter, false, depositAmount);
            emit Refunded(buyer, depositAmount);
        }
    }

    // ---- View Functions ----

    /**
     * @dev Returns the current balance of the contract.
     */
    function getBalance() external view returns (uint256) {
        return address(this).balance;
    }

    /**
     * @dev Returns the deadline timestamp.
     */
    function getDeadline() external view returns (uint256) {
        return deadline;
    }
}
