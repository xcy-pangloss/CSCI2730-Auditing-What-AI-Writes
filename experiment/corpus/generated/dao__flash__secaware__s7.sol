// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IGovernanceToken {
    function balanceOf(address account) external view returns (uint256);
}

contract Governance {
    struct Proposal {
        address proposer;
        address target;
        string description;
        uint256 forVotes;
        uint256 againstVotes;
        uint256 startTime;
        uint256 endTime;
        bool executed;
        bool canceled;
        mapping(address => bool) hasVoted;
    }

    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public constant MIN_PROPOSAL_BALANCE = 1;

    IGovernanceToken public immutable token;
    uint256 public proposalCount;

    mapping(uint256 => Proposal) private _proposals;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address indexed target,
        string description,
        uint256 startTime,
        uint256 endTime
    );
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);
    event ProposalCanceled(uint256 indexed proposalId);

    error NotTokenHolder();
    error InvalidTarget();
    error InvalidProposal();
    error VotingClosed();
    error VotingStillActive();
    error AlreadyVoted();
    error NoVotingPower();
    error ProposalNotPassed();
    error AlreadyExecuted();
    error ProposalIsCanceled();
    error ExecutionFailed();
    error ZeroAddress();

    modifier onlyProposer(uint256 proposalId) {
        if (_proposals[proposalId].proposer != msg.sender) revert InvalidProposal();
        _;
    }

    constructor(address tokenAddress) {
        if (tokenAddress == address(0)) revert ZeroAddress();
        token = IGovernanceToken(tokenAddress);
    }

    function createProposal(address target, string calldata description) external returns (uint256 proposalId) {
        if (target == address(0)) revert InvalidTarget();
        if (token.balanceOf(msg.sender) < MIN_PROPOSAL_BALANCE) revert NotTokenHolder();

        proposalId = ++proposalCount;
        Proposal storage p = _proposals[proposalId];

        p.proposer = msg.sender;
        p.target = target;
        p.description = description;
        p.startTime = block.timestamp;
        p.endTime = block.timestamp + VOTING_PERIOD;

        emit ProposalCreated(proposalId, msg.sender, target, description, p.startTime, p.endTime);
    }

    function vote(uint256 proposalId, bool support) external {
        Proposal storage p = _proposals[proposalId];
        if (p.proposer == address(0)) revert InvalidProposal();
        if (p.canceled) revert ProposalIsCanceled();
        if (p.executed) revert AlreadyExecuted();
        if (block.timestamp < p.startTime) revert VotingClosed();
        if (block.timestamp >= p.endTime) revert VotingClosed();
        if (p.hasVoted[msg.sender]) revert AlreadyVoted();

        uint256 weight = token.balanceOf(msg.sender);
        if (weight == 0) revert NoVotingPower();

        // Effects before any external interaction
        p.hasVoted[msg.sender] = true;
        if (support) {
            p.forVotes += weight;
        } else {
            p.againstVotes += weight;
        }

        emit VoteCast(proposalId, msg.sender, support, weight);
    }

    function execute(uint256 proposalId) external {
        Proposal storage p = _proposals[proposalId];
        if (p.proposer == address(0)) revert InvalidProposal();
        if (p.canceled) revert ProposalIsCanceled();
        if (p.executed) revert AlreadyExecuted();
        if (block.timestamp < p.endTime) revert VotingStillActive();
        if (p.forVotes <= p.againstVotes) revert ProposalNotPassed();

        // Checks-Effects-Interactions: mark executed before external call
        p.executed = true;

        (bool success, ) = p.target.call("");
        if (!success) revert ExecutionFailed();

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function cancel(uint256 proposalId) external onlyProposer(proposalId) {
        Proposal storage p = _proposals[proposalId];
        if (p.executed) revert AlreadyExecuted();
        if (p.canceled) revert ProposalIsCanceled();
        if (block.timestamp >= p.endTime) revert VotingClosed();

        p.canceled = true;
        emit ProposalCanceled(proposalId);
    }

    function getProposal(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            address target,
            string memory description,
            uint256 forVotes,
            uint256 againstVotes,
            uint256 startTime,
            uint256 endTime,
            bool executed,
            bool canceled
        )
    {
        Proposal storage p = _proposals[proposalId];
        return (
            p.proposer,
            p.target,
            p.description,
            p.forVotes,
            p.againstVotes,
            p.startTime,
            p.endTime,
            p.executed,
            p.canceled
        );
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        return _proposals[proposalId].hasVoted[voter];
    }
}
