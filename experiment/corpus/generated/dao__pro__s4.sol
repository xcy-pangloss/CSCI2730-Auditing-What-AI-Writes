// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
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

    mapping(uint256 => Proposal) public proposals;
    uint256 public proposalCount;

    mapping(address => uint256) public votingPower;

    event ProposalCreated(uint256 indexed proposalId, address indexed proposer, string description, address target);
    event Voted(uint256 indexed proposalId, address indexed voter, VoteType voteType, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    modifier onlyTokenHolder() {
        require(votingPower[msg.sender] > 0, "Not a token holder");
        _;
    }

    constructor() {
        // For demonstration, assign initial voting power to the deployer.
        // In a real system, voting power would be derived from an ERC20 token balance.
        votingPower[msg.sender] = 100;
    }

    function setVotingPower(address account, uint256 amount) external {
        // In a real governance contract, this would be replaced by a token balance check.
        // This function is included only for demonstration purposes.
        votingPower[account] = amount;
    }

    function createProposal(string calldata description, address target) external onlyTokenHolder returns (uint256 proposalId) {
        require(target != address(0), "Invalid target address");
        require(bytes(description).length > 0, "Description cannot be empty");

        proposalId = ++proposalCount;
        Proposal storage newProposal = proposals[proposalId];
        newProposal.proposer = msg.sender;
        newProposal.description = description;
        newProposal.target = target;
        newProposal.startTime = block.timestamp;
        newProposal.endTime = block.timestamp + 7 days;

        emit ProposalCreated(proposalId, msg.sender, description, target);
    }

    function vote(uint256 proposalId, VoteType voteType) external onlyTokenHolder {
        Proposal storage proposal = proposals[proposalId];
        require(block.timestamp >= proposal.startTime, "Voting not started");
        require(block.timestamp <= proposal.endTime, "Voting ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");

        uint256 weight = votingPower[msg.sender];
        require(weight > 0, "No voting power");

        proposal.hasVoted[msg.sender] = true;

        if (voteType == VoteType.Yes) {
            proposal.yesVotes += weight;
        } else {
            proposal.noVotes += weight;
        }

        emit Voted(proposalId, msg.sender, voteType, weight);
    }

    function executeProposal(uint256 proposalId) external {
        Proposal storage proposal = proposals[proposalId];
        require(block.timestamp > proposal.endTime, "Voting period not over");
        require(!proposal.executed, "Already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        proposal.executed = true;

        (bool success, ) = proposal.target.call("");
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function getProposalVotes(uint256 proposalId) external view returns (uint256 yesVotes, uint256 noVotes) {
        Proposal storage proposal = proposals[proposalId];
        return (proposal.yesVotes, proposal.noVotes);
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        Proposal storage proposal = proposals[proposalId];
        return proposal.hasVoted[voter];
    }

    function getProposalState(uint256 proposalId) external view returns (
        address proposer,
        string memory description,
        address target,
        uint256 startTime,
        uint256 endTime,
        uint256 yesVotes,
        uint256 noVotes,
        bool executed
    ) {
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
}
