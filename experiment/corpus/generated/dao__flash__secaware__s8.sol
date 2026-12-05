// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IToken {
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

    IToken public immutable token;
    uint256 public proposalCount;
    mapping(uint256 => Proposal) private proposals;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address indexed target,
        string description,
        uint256 startTime,
        uint256 endTime
    );
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor, bool success);
    event ProposalCanceled(uint256 indexed proposalId, address indexed canceler);

    error NotTokenHolder();
    error InvalidTarget();
    error InvalidProposal();
    error VotingClosed();
    error VotingStillActive();
    error AlreadyVoted();
    error NoVotingPower();
    error AlreadyExecuted();
    error AlreadyCanceled();
    error ProposalNotPassed();
    error ExecutionFailed();
    error NotProposer();
    error ZeroAddress();

    modifier onlyTokenHolder() {
        if (token.balanceOf(msg.sender) < MIN_PROPOSAL_BALANCE) revert NotTokenHolder();
        _;
    }

    constructor(address _token) {
        if (_token == address(0)) revert ZeroAddress();
        token = IToken(_token);
    }

    function createProposal(
        string calldata description,
        address target
    ) external onlyTokenHolder returns (uint256 proposalId) {
        if (target == address(0)) revert InvalidTarget();
        if (bytes(description).length == 0) revert InvalidProposal();

        proposalId = proposalCount;
        unchecked {
            proposalCount = proposalId + 1;
        }

        Proposal storage p = proposals[proposalId];
        p.proposer = msg.sender;
        p.target = target;
        p.description = description;
        p.startTime = block.timestamp;
        p.endTime = block.timestamp + VOTING_PERIOD;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            target,
            description,
            p.startTime,
            p.endTime
        );
    }

    function vote(uint256 proposalId, bool support) external {
        if (proposalId >= proposalCount) revert InvalidProposal();
        Proposal storage p = proposals[proposalId];
        if (p.canceled) revert AlreadyCanceled();
        if (p.executed) revert AlreadyExecuted();
        if (block.timestamp < p.startTime) revert VotingClosed();
        if (block.timestamp >= p.endTime) revert VotingClosed();
        if (p.hasVoted[msg.sender]) revert AlreadyVoted();

        uint256 weight = token.balanceOf(msg.sender);
        if (weight == 0) revert NoVotingPower();

        // Effects before interactions
        p.hasVoted[msg.sender] = true;
        if (support) {
            p.forVotes += weight;
        } else {
            p.againstVotes += weight;
        }

        emit VoteCast(proposalId, msg.sender, support, weight);
    }

    function execute(uint256 proposalId) external {
        if (proposalId >= proposalCount) revert InvalidProposal();
        Proposal storage p = proposals[proposalId];
        if (p.canceled) revert AlreadyCanceled();
        if (p.executed) revert AlreadyExecuted();
        if (block.timestamp < p.endTime) revert VotingStillActive();
        if (p.forVotes <= p.againstVotes) revert ProposalNotPassed();

        // Effects before interactions
        p.executed = true;

        (bool success, ) = p.target.call("");
        if (!success) revert ExecutionFailed();

        emit ProposalExecuted(proposalId, msg.sender, success);
    }

    function cancel(uint256 proposalId) external {
        if (proposalId >= proposalCount) revert InvalidProposal();
        Proposal storage p = proposals[proposalId];
        if (p.canceled) revert AlreadyCanceled();
        if (p.executed) revert AlreadyExecuted();
        if (msg.sender != p.proposer) revert NotProposer();

        p.canceled = true;

        emit ProposalCanceled(proposalId, msg.sender);
    }

    function getProposal(
        uint256 proposalId
    )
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
        if (proposalId >= proposalCount) revert InvalidProposal();
        Proposal storage p = proposals[proposalId];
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
        if (proposalId >= proposalCount) revert InvalidProposal();
        return proposals[proposalId].hasVoted[voter];
    }

    function isPassing(uint256 proposalId) external view returns (bool) {
        if (proposalId >= proposalCount) revert InvalidProposal();
        Proposal storage p = proposals[proposalId];
        return !p.canceled && !p.executed && p.forVotes > p.againstVotes;
    }
}
