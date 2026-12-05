// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract Escrow {
    enum State {
        AWAITING_DEPOSIT,
        AWAITING_DELIVERY,
        DELIVERED,
        COMPLETED,
        REFUNDED,
        DISPUTED,
        RESOLVED
    }

    address public immutable buyer;
    address public immutable seller;
    address public immutable arbiter;

    uint256 public constant DELIVERY_PERIOD = 30 days;

    State public state;
    uint256 public depositAmount;
    uint256 public depositedAt;

    event Deposited(address indexed buyer, uint256 amount);
    event DeliveryConfirmed(address indexed seller);
    event PaymentReleased(address indexed buyer, address indexed seller, uint256 amount);
    event Refunded(address indexed buyer, uint256 amount);
    event DisputeRaised(address indexed initiator);
    event DisputeResolved(address indexed arbiter, bool sellerFavored, uint256 amount);

    error Unauthorized();
    error InvalidState();
    error InvalidAmount();
    error TransferFailed();
    error DeliveryPeriodNotExpired();
    error DeliveryPeriodExpired();

    modifier onlyBuyer() {
        if (msg.sender != buyer) revert Unauthorized();
        _;
    }

    modifier onlySeller() {
        if (msg.sender != seller) revert Unauthorized();
        _;
    }

    modifier onlyArbiter() {
        if (msg.sender != arbiter) revert Unauthorized();
        _;
    }

    modifier inState(State expected) {
        if (state != expected) revert InvalidState();
        _;
    }

    constructor(address _seller, address _arbiter) {
        require(_seller != address(0), "Invalid seller");
        require(_arbiter != address(0), "Invalid arbiter");
        require(_seller != msg.sender, "Buyer cannot be seller");
        require(_arbiter != msg.sender, "Buyer cannot be arbiter");
        require(_arbiter != _seller, "Arbiter cannot be seller");

        buyer = msg.sender;
        seller = _seller;
        arbiter = _arbiter;
        state = State.AWAITING_DEPOSIT;
    }

    function deposit() external payable onlyBuyer inState(State.AWAITING_DEPOSIT) {
        if (msg.value == 0) revert InvalidAmount();
        depositAmount = msg.value;
        depositedAt = block.timestamp;
        state = State.AWAITING_DELIVERY;
        emit Deposited(msg.sender, msg.value);
    }

    function confirmDelivery() external onlySeller inState(State.AWAITING_DELIVERY) {
        state = State.DELIVERED;
        emit DeliveryConfirmed(msg.sender);
    }

    function release() external onlyBuyer inState(State.DELIVERED) {
        state = State.COMPLETED;
        uint256 amount = depositAmount;
        depositAmount = 0;
        (bool ok, ) = payable(seller).call{value: amount}("");
        if (!ok) revert TransferFailed();
        emit PaymentReleased(buyer, seller, amount);
    }

    function refund() external onlyBuyer inState(State.AWAITING_DELIVERY) {
        if (block.timestamp < depositedAt + DELIVERY_PERIOD) {
            revert DeliveryPeriodNotExpired();
        }
        state = State.REFUNDED;
        uint256 amount = depositAmount;
        depositAmount = 0;
        (bool ok, ) = payable(buyer).call{value: amount}("");
        if (!ok) revert TransferFailed();
        emit Refunded(buyer, amount);
    }

    function raiseDispute() external inState(State.AWAITING_DELIVERY) {
        if (msg.sender != buyer && msg.sender != seller) revert Unauthorized();
        if (msg.sender == buyer) {
            if (block.timestamp < depositedAt + DELIVERY_PERIOD) {
                revert DeliveryPeriodNotExpired();
            }
        }
        state = State.DISPUTED;
        emit DisputeRaised(msg.sender);
    }

    function resolveDispute(bool sellerFavored) external onlyArbiter inState(State.DISPUTED) {
        state = State.RESOLVED;
        uint256 amount = depositAmount;
        depositAmount = 0;
        address recipient = sellerFavored ? seller : buyer;
        (bool ok, ) = payable(recipient).call{value: amount}("");
        if (!ok) revert TransferFailed();
        emit DisputeResolved(msg.sender, sellerFavored, amount);
    }
}
