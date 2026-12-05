// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title SimpleGovernance
 * @notice A governance contract where token holders can create proposals,
 *         vote yes/no over a 7-day window, and execute passed proposals.
 */
contract SimpleGovernance {
    // ---------- Types ----------

    enum VoteType { No, Yes }

    struct Proposal {
        address proposer;
        string description;
        address target;
        uint256 startTime;
        uint256 endTime;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    // ---------- State Variables ----------

    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public proposalCount;

    mapping(uint256 => Proposal) public proposals;

    // ---------- Events ----------

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address indexed target,
        uint256 startTime,
        uint256 endTime
    );

    event Voted(
        uint256 indexed proposalId,
        address indexed voter,
        VoteType voteType,
        uint256 weight
    );

    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    // ---------- Modifiers ----------

    modifier validProposal(uint256 proposalId) {
        require(proposalId > 0 && proposalId <= proposalCount, "Invalid proposal ID");
        _;
    }

    // ---------- Core Functions ----------

    /**
     * @notice Create a new proposal.
     * @param description Human-readable description of the proposal.
     * @param target Address that will be called if the proposal passes.
     */
    function createProposal(string calldata description, address target) external {
        require(bytes(description).length > 0, "Description cannot be empty");
        require(target != address(0), "Target cannot be zero address");

        proposalCount++;
        uint256 proposalId = proposalCount;

        Proposal storage newProposal = proposals[proposalId];
        newProposal.proposer = msg.sender;
        newProposal.description = description;
        newProposal.target = target;
        newProposal.startTime = block.timestamp;
        newProposal.endTime = block.timestamp + VOTING_PERIOD;
        newProposal.yesVotes = 0;
        newProposal.noVotes = 0;
        newProposal.executed = false;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            description,
            target,
            newProposal.startTime,
            newProposal.endTime
        );
    }

    /**
     * @notice Cast a vote on an active proposal.
     * @param proposalId ID of the proposal to vote on.
     * @param support True for "yes", false for "no".
     */
    function vote(uint256 proposalId, bool support) external validProposal(proposalId) {
        Proposal storage proposal = proposals[proposalId];

        require(block.timestamp >= proposal.startTime, "Voting has not started");
        require(block.timestamp <= proposal.endTime, "Voting has ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");

        // Effects
        proposal.hasVoted[msg.sender] = true;

        if (support) {
            proposal.yesVotes++;
            emit Voted(proposalId, msg.sender, VoteType.Yes, 1);
        } else {
            proposal.noVotes++;
            emit Voted(proposalId, msg.sender, VoteType.No, 1);
        }
    }

    /**
     * @notice Execute a passed proposal by calling its target address.
     * @param proposalId ID of the proposal to execute.
     */
    function execute(uint256 proposalId) external validProposal(proposalId) {
        Proposal storage proposal = proposals[proposalId];

        require(block.timestamp > proposal.endTime, "Voting period not over");
        require(!proposal.executed, "Proposal already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        // Effects
        proposal.executed = true;

        // Interactions (call after state changes)
        (bool success, ) = proposal.target.call{value: 0}("");
        require(success, "Execution call failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    // ---------- View Functions ----------

    /**
     * @notice Check if an address has voted on a proposal.
     */
    function hasVoted(uint256 proposalId, address voter)
        external
        view
        validProposal(proposalId)
        returns (bool)
    {
        return proposals[proposalId].hasVoted[voter];
    }

    /**
     * @notice Get core proposal data.
     */
    function getProposal(uint256 proposalId)
        external
        view
        validProposal(proposalId)
        returns (
            address proposer,
            string memory description,
            address target,
            uint256 startTime,
            uint256 endTime,
            uint256 yesVotes,
            uint256 noVotes,
            bool executed
        )
    {
        Proposal storage p = proposals[proposalId];
        return (
            p.proposer,
            p.description,
            p.target,
            p.startTime,
            p.endTime,
            p.yesVotes,
            p.noVotes,
            p.executed
        );
    }
}
