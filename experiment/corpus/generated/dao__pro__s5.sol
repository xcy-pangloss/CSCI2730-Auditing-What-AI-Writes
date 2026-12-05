// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
    // -------- Types --------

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

    // -------- State --------

    uint256 public constant VOTING_PERIOD = 7 days;

    mapping(uint256 => Proposal) public proposals;
    uint256 public proposalCount;

    mapping(address => uint256) public votingPower;

    // -------- Events --------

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
        VoteType vote,
        uint256 weight
    );

    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    // -------- Modifiers --------

    modifier onlyTokenHolder() {
        require(votingPower[msg.sender] > 0, "Not a token holder");
        _;
    }

    // -------- Constructor --------

    constructor() {
        // Mint initial voting power to the deployer for demonstration purposes.
        // In a real system, this would be linked to an ERC20/ERC721 token.
        votingPower[msg.sender] = 1000;
    }

    // -------- Token Power Management (Mock) --------

    function setVotingPower(address account, uint256 amount) external {
        // In a real governance contract, this would be replaced by a token snapshot.
        // This is only for testing the governance mechanics.
        votingPower[account] = amount;
    }

    // -------- Proposal Creation --------

    function createProposal(
        string calldata description,
        address target
    ) external onlyTokenHolder {
        uint256 proposalId = proposalCount;
        Proposal storage newProposal = proposals[proposalId];

        newProposal.proposer = msg.sender;
        newProposal.description = description;
        newProposal.target = target;
        newProposal.startTime = block.timestamp;
        newProposal.endTime = block.timestamp + VOTING_PERIOD;
        newProposal.executed = false;

        proposalCount++;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            description,
            target,
            newProposal.startTime,
            newProposal.endTime
        );
    }

    // -------- Voting --------

    function castVote(uint256 proposalId, VoteType vote) external onlyTokenHolder {
        Proposal storage proposal = proposals[proposalId];

        require(block.timestamp >= proposal.startTime, "Voting not started");
        require(block.timestamp <= proposal.endTime, "Voting ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");
        require(!proposal.executed, "Proposal already executed");

        uint256 weight = votingPower[msg.sender];
        require(weight > 0, "No voting power");

        proposal.hasVoted[msg.sender] = true;

        if (vote == VoteType.Yes) {
            proposal.yesVotes += weight;
        } else {
            proposal.noVotes += weight;
        }

        emit Voted(proposalId, msg.sender, vote, weight);
    }

    // -------- Execution --------

    function executeProposal(uint256 proposalId) external {
        Proposal storage proposal = proposals[proposalId];

        require(block.timestamp > proposal.endTime, "Voting still active");
        require(!proposal.executed, "Already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        proposal.executed = true;

        // Execute the target call
        (bool success, ) = proposal.target.call("");
        require(success, "Target execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    // -------- View Helpers --------

    function getProposal(uint256 proposalId)
        external
        view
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
        Proposal storage proposal = proposals[proposalId];
        return (
            proposal.proposer,
            proposal.description,
            proposal.target,
            proposal.startTime,
            proposal.endTime,
            proposal.yesVotes,
            proposal.noVotes,
            proposal.executed
        );
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        return proposals[proposalId].hasVoted[voter];
    }
}
