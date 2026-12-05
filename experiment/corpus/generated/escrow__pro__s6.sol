// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title Escrow
 * @dev A simple escrow contract with arbitration.
 * Flow:
 * 1. Buyer deposits ether via deposit().
 * 2. Seller confirms delivery via confirmDelivery().
 * 3. Buyer releases payment via release().
 * 4. If seller does not confirm delivery within 30 days, buyer can request a refund via refund().
 * 5. An arbiter can resolve disputes via resolveDispute().
 */
contract Escrow {
    // --- State Variables ---

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public immutable depositDeadline; // Timestamp after which buyer can request refund if not delivered

    uint256 public depositAmount;
    bool public isDeposited;
    bool public isDelivered;
    bool public isReleased;
    bool public isRefunded;
    bool public isDisputed;

    // --- Events ---

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed raiser);
    event DisputeResolved(address indexed winner, uint256 amount);

    // --- Modifiers ---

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

    modifier inState(bool _isDeposited, bool _isDelivered, bool _isReleased, bool _isRefunded, bool _isDisputed) {
        require(isDeposited == _isDeposited, "Invalid deposit state");
        require(isDelivered == _isDelivered, "Invalid delivery state");
        require(isReleased == _isReleased, "Invalid release state");
        require(isRefunded == _isRefunded, "Invalid refund state");
        require(isDisputed == _isDisputed, "Invalid dispute state");
        _;
    }

    // --- Constructor ---

    /**
     * @dev Sets the buyer, seller, and arbiter addresses, and the deposit deadline.
     * @param _seller Address of the seller.
     * @param _arbiter Address of the arbiter.
     * @param _depositDurationSeconds Duration in seconds after contract deployment during which the seller must confirm delivery.
     */
    constructor(address _seller, address _arbiter, uint256 _depositDurationSeconds) {
        require(_seller != address(0), "Seller address cannot be zero");
        require(_arbiter != address(0), "Arbiter address cannot be zero");
        require(_seller != msg.sender, "Seller cannot be buyer");
        require(_arbiter != msg.sender, "Arbiter cannot be buyer");
        require(_arbiter != _seller, "Arbiter cannot be seller");
        require(_depositDurationSeconds > 0, "Duration must be positive");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        depositDeadline = block.timestamp + _depositDurationSeconds;
    }

    // --- Core Functions ---

    /**
     * @dev Buyer deposits ether into the escrow.
     * Can only be called once, before delivery, refund, or dispute.
     */
    function deposit()
        external
        payable
        onlyBuyer
        inState(false, false, false, false, false)
    {
        require(msg.value > 0, "Deposit amount must be greater than zero");
        require(!isDeposited, "Funds already deposited");

        isDeposited = true;
        depositAmount = msg.value;

        emit Deposited(buyer, msg.value);
    }

    /**
     * @dev Seller confirms delivery of goods/services.
     * Can only be called after deposit, before release, refund, or dispute.
     */
    function confirmDelivery()
        external
        onlySeller
        inState(true, false, false, false, false)
    {
        require(!isDelivered, "Delivery already confirmed");

        isDelivered = true;

        emit DeliveryConfirmed(seller);
    }

    /**
     * @dev Buyer releases payment to the seller after delivery confirmation.
     * Can only be called after delivery is confirmed, before release, refund, or dispute.
     */
    function release()
        external
        onlyBuyer
        inState(true, true, false, false, false)
    {
        require(!isReleased, "Payment already released");

        isReleased = true;
        uint256 amount = depositAmount;
        depositAmount = 0;

        (bool success, ) = seller.call{value: amount}("");
        require(success, "Transfer to seller failed");

        emit PaymentReleased(seller, amount);
    }

    /**
     * @dev Buyer requests a refund if the seller did not confirm delivery within the deadline.
     * Can only be called after the deposit deadline has passed, without delivery, release, refund, or dispute.
     */
    function refund()
        external
        onlyBuyer
        inState(true, false, false, false, false)
    {
        require(block.timestamp > depositDeadline, "Deposit deadline has not passed yet");
        require(!isRefunded, "Refund already processed");

        isRefunded = true;
        uint256 amount = depositAmount;
        depositAmount = 0;

        (bool success, ) = buyer.call{value: amount}("");
        require(success, "Transfer to buyer failed");

        emit Refunded(buyer, amount);
    }

    /**
     * @dev Allows either buyer or seller to raise a dispute.
     * Can only be called after deposit, before delivery confirmation, release, refund, or dispute.
     */
    function raiseDispute()
        external
        inState(true, false, false, false, false)
    {
        require(msg.sender == buyer || msg.sender == seller, "Only buyer or seller can raise dispute");
        require(!isDisputed, "Dispute already raised");

        isDisputed = true;

        emit DisputeRaised(msg.sender);
    }

    /**
     * @dev Arbiter resolves the dispute by sending funds to either buyer or seller.
     * Can only be called after a dispute is raised, before release or refund.
     * @param _resolveToBuyer If true, funds are sent to the buyer; if false, to the seller.
     */
    function resolveDispute(bool _resolveToBuyer)
        external
        onlyArbiter
        inState(true, false, false, false, true)
    {
        require(isDisputed, "No dispute to resolve");

        address payable recipient;
        if (_resolveToBuyer) {
            isRefunded = true;
            recipient = payable(buyer);
        } else {
            isReleased = true;
            recipient = payable(seller);
        }

        uint256 amount = depositAmount;
        depositAmount = 0;

        (bool success, ) = recipient.call{value: amount}("");
        require(success, "Transfer failed");

        emit DisputeResolved(recipient, amount);
    }

    /**
     * @dev Returns the current balance of the contract.
     */
    function getBalance() external view returns (uint256) {
        return address(this).balance;
    }
}
