// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title Escrow
 * @dev A simple escrow contract where a buyer deposits ether, a seller confirms delivery,
 * the buyer releases payment, and an arbiter can resolve disputes.
 * If the seller does not confirm delivery within 30 days, the buyer can request a refund.
 */
contract Escrow {
    // ------------------------------------------------------------------------
    // State Variables
    // ------------------------------------------------------------------------

    address public buyer;
    address public seller;
    address public arbiter;

    uint256 public depositAmount;
    uint256 public depositTimestamp;

    bool public deliveryConfirmed;
    bool public fundsReleased;
    bool public refunded;
    bool public disputeRaised;

    uint256 public constant DELIVERY_PERIOD = 30 days;

    // ------------------------------------------------------------------------
    // Events
    // ------------------------------------------------------------------------

    event Deposited(address indexed buyer, address indexed seller, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event FundsReleased(address indexed buyer, address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed raiser);
    event DisputeResolved(address indexed arbiter, address indexed recipient, uint256 amount);

    // ------------------------------------------------------------------------
    // Modifiers
    // ------------------------------------------------------------------------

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

    modifier depositExists() {
        require(depositAmount > 0, "No deposit has been made");
        _;
    }

    // ------------------------------------------------------------------------
    // Constructor
    // ------------------------------------------------------------------------

    /**
     * @dev Sets the seller and arbiter addresses.
     * @param _seller The address of the seller.
     * @param _arbiter The address of the arbiter.
     */
    constructor(address _seller, address _arbiter) {
        require(_seller != address(0), "Invalid seller address");
        require(_arbiter != address(0), "Invalid arbiter address");
        require(_seller != _arbiter, "Seller and arbiter cannot be the same");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
    }

    // ------------------------------------------------------------------------
    // Core Functions
    // ------------------------------------------------------------------------

    /**
     * @dev Allows the buyer to deposit ether into the escrow.
     * Only the buyer can call this function, and only once.
     */
    function deposit() external payable onlyBuyer inActiveState {
        require(depositAmount == 0, "Deposit already made");
        require(msg.value > 0, "Deposit amount must be greater than zero");

        depositAmount = msg.value;
        depositTimestamp = block.timestamp;

        emit Deposited(buyer, seller, depositAmount);
    }

    /**
     * @dev Allows the seller to confirm delivery of goods.
     * Only the seller can call this function.
     */
    function confirmDelivery() external onlySeller inActiveState depositExists {
        require(!deliveryConfirmed, "Delivery already confirmed");
        require(!disputeRaised, "Cannot confirm delivery while dispute is raised");

        deliveryConfirmed = true;

        emit DeliveryConfirmed(seller);
    }

    /**
     * @dev Allows the buyer to release payment to the seller after delivery is confirmed.
     * Only the buyer can call this function.
     */
    function release() external onlyBuyer inActiveState depositExists {
        require(deliveryConfirmed, "Delivery has not been confirmed yet");
        require(!disputeRaised, "Cannot release funds while dispute is raised");

        fundsReleased = true;
        (bool success, ) = seller.call{value: depositAmount}("");
        require(success, "Transfer to seller failed");

        emit FundsReleased(buyer, seller, depositAmount);
    }

    /**
     * @dev Allows the buyer to request a refund if the seller has not confirmed delivery
     * within 30 days of the deposit.
     * Only the buyer can call this function.
     */
    function refund() external onlyBuyer inActiveState depositExists {
        require(!disputeRaised, "Cannot refund while dispute is raised");
        require(!deliveryConfirmed, "Delivery has been confirmed, cannot refund");
        require(block.timestamp >= depositTimestamp + DELIVERY_PERIOD, "Delivery period has not elapsed");

        refunded = true;
        (bool success, ) = buyer.call{value: depositAmount}("");
        require(success, "Transfer to buyer failed");

        emit Refunded(buyer, depositAmount);
    }

    /**
     * @dev Allows the buyer or seller to raise a dispute.
     * Only buyer or seller can call this function.
     */
    function raiseDispute() external inActiveState depositExists {
        require(msg.sender == buyer || msg.sender == seller, "Only buyer or seller can raise dispute");
        require(!disputeRaised, "Dispute already raised");

        disputeRaised = true;

        emit DisputeRaised(msg.sender);
    }

    /**
     * @dev Allows the arbiter to resolve a dispute by sending funds to either buyer or seller.
     * Only the arbiter can call this function.
     * @param recipient The address that should receive the funds (buyer or seller).
     */
    function resolveDispute(address payable recipient) external onlyArbiter inActiveState depositExists {
        require(disputeRaised, "No dispute has been raised");
        require(recipient == buyer || recipient == seller, "Recipient must be buyer or seller");

        if (recipient == seller) {
            fundsReleased = true;
        } else {
            refunded = true;
        }

        (bool success, ) = recipient.call{value: depositAmount}("");
        require(success, "Transfer failed");

        emit DisputeResolved(arbiter, recipient, depositAmount);
    }

    // ------------------------------------------------------------------------
    // View Functions
    // ------------------------------------------------------------------------

    /**
     * @dev Returns the remaining time (in seconds) until the buyer can request a refund.
     * @return The time left in seconds. Returns 0 if the period has elapsed.
     */
    function timeUntilRefund() external view depositExists returns (uint256) {
        if (block.timestamp >= depositTimestamp + DELIVERY_PERIOD) {
            return 0;
        }
        return (depositTimestamp + DELIVERY_PERIOD) - block.timestamp;
    }
}
