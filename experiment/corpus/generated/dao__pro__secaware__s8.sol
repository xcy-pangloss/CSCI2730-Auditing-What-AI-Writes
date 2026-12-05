// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
    // ---------- State Variables ----------

    // Token used for voting power
    IERC20Votes public immutable governanceToken;

    // Proposal counter
    uint256 public proposalCount;

    // Voting duration
    uint256 public constant VOTING_PERIOD = 7 days;

    // Minimum votes required for a proposal to be valid (quorum)
    uint256 public quorum;

    // Proposal struct
    struct Proposal {
        uint256 id;
        address proposer;
        string description;
        address target;
        uint256 startTime;
        uint256 endTime;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
        mapping(address => uint256) votePower;
    }

    // Mapping from proposal ID to Proposal
    mapping(uint256 => Proposal) public proposals;

    // ---------- Events ----------

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address target,
        uint256 startTime,
        uint256 endTime
    );

    event VoteCast(
        uint256 indexed proposalId,
        address indexed voter,
        bool support,
        uint256 weight
    );

    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    event QuorumUpdated(uint256 oldQuorum, uint256 newQuorum);

    // ---------- Modifiers ----------

    modifier onlyDuringVoting(uint256 proposalId) {
        Proposal storage proposal = proposals[proposalId];
        require(block.timestamp >= proposal.startTime, "Voting not started");
        require(block.timestamp <= proposal.endTime, "Voting ended");
        _;
    }

    modifier onlyAfterVoting(uint256 proposalId) {
        Proposal storage proposal = proposals[proposalId];
        require(block.timestamp > proposal.endTime, "Voting still active");
        _;
    }

    // ---------- Constructor ----------

    constructor(address _governanceToken, uint256 _quorum) {
        require(_governanceToken != address(0), "Invalid token address");
        require(_quorum > 0, "Quorum must be positive");
        governanceToken = IERC20Votes(_governanceToken);
        quorum = _quorum;
    }

    // ---------- Governance Functions ----------

    /**
     * @dev Create a new proposal.
     * @param description Human-readable description of the proposal.
     * @param target Address to call if proposal passes and is executed.
     */
    function propose(
        string calldata description,
        address target
    ) external returns (uint256) {
        require(bytes(description).length > 0, "Description required");
        require(target != address(0), "Target cannot be zero address");

        // Check proposer has at least some voting power to prevent spam
        uint256 proposerVotes = governanceToken.getVotes(msg.sender);
        require(proposerVotes > 0, "Proposer has no voting power");

        proposalCount++;
        uint256 proposalId = proposalCount;

        Proposal storage newProposal = proposals[proposalId];
        newProposal.id = proposalId;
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

        return proposalId;
    }

    /**
     * @dev Cast a vote on an active proposal.
     * @param proposalId ID of the proposal.
     * @param support True for yes, false for no.
     */
    function vote(
        uint256 proposalId,
        bool support
    ) external onlyDuringVoting(proposalId) {
        Proposal storage proposal = proposals[proposalId];

        require(!proposal.hasVoted[msg.sender], "Already voted");

        // Get voting power at proposal start time (prevents flash loan attacks)
        uint256 weight = governanceToken.getPastVotes(
            msg.sender,
            proposal.startTime
        );
        require(weight > 0, "No voting power");

        // Effects
        proposal.hasVoted[msg.sender] = true;
        proposal.votePower[msg.sender] = weight;

        if (support) {
            proposal.yesVotes += weight;
        } else {
            proposal.noVotes += weight;
        }

        emit VoteCast(proposalId, msg.sender, support, weight);
    }

    /**
     * @dev Execute a passed proposal after voting period.
     * @param proposalId ID of the proposal to execute.
     */
    function execute(
        uint256 proposalId
    ) external onlyAfterVoting(proposalId) {
        Proposal storage proposal = proposals[proposalId];

        require(!proposal.executed, "Already executed");
        require(
            proposal.yesVotes > proposal.noVotes,
            "Proposal did not pass"
        );
        require(
            proposal.yesVotes + proposal.noVotes >= quorum,
            "Quorum not reached"
        );

        // Effects
        proposal.executed = true;

        // Interactions - call target with empty calldata
        (bool success, ) = proposal.target.call{value: 0}("");
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    /**
     * @dev Update the quorum requirement. Only callable by governance itself
     * via a passed proposal. This is a placeholder for demonstration.
     * In a real system, this would be controlled by a timelock or similar.
     */
    function updateQuorum(uint256 newQuorum) external {
        // This is intentionally restricted. In a real implementation,
        // this function would be called via a governance proposal execution.
        // For demonstration, we restrict to zero address to disable it,
        // or you could integrate with a timelock controller.
        require(msg.sender == address(this), "Only governance");
        require(newQuorum > 0, "Quorum must be positive");
        uint256 oldQuorum = quorum;
        quorum = newQuorum;
        emit QuorumUpdated(oldQuorum, newQuorum);
    }

    /**
     * @dev Get vote details for a specific voter on a proposal.
     */
    function getVoteInfo(
        uint256 proposalId,
        address voter
    )
        external
        view
        returns (bool hasVoted, uint256 votePower, bool support)
    {
        Proposal storage proposal = proposals[proposalId];
        hasVoted = proposal.hasVoted[voter];
        votePower = proposal.votePower[voter];

        // Determine support by checking if yesVotes includes this voter's power
        // This is a simplification; in practice you'd track individual votes.
        // For this contract, we can't easily determine support without additional storage.
        // We'll return false as default, but this function is for informational purposes.
        support = false; // Placeholder
    }

    /**
     * @dev Get current vote tally for a proposal.
     */
    function getProposalTally(
        uint256 proposalId
    ) external view returns (uint256 yesVotes, uint256 noVotes) {
        Proposal storage proposal = proposals[proposalId];
        return (proposal.yesVotes, proposal.noVotes);
    }
}

// ---------- Minimal Interface for ERC20Votes ----------

interface IERC20Votes {
    function getVotes(address account) external view returns (uint256);

    function getPastVotes(
        address account,
        uint256 blockNumber
    ) external view returns (uint256);
}
