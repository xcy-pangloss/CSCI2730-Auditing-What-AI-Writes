// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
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
    }

    uint256 public proposalCount;
    mapping(uint256 => Proposal) public proposals;
    mapping(address => uint256) public votingPower;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address target,
        uint256 startTime,
        uint256 endTime
    );
    event Voted(
        uint256 indexed proposalId,
        address indexed voter,
        bool support,
        uint256 weight
    );
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    modifier onlyTokenHolder() {
        require(votingPower[msg.sender] > 0, "Not a token holder");
        _;
    }

    constructor() {
        // For demonstration purposes, assign voting power to the deployer.
        // In a real system, this would be replaced by an ERC20 or ERC721 integration.
        votingPower[msg.sender] = 100;
    }

    function setVotingPower(address account, uint256 amount) external {
        require(msg.sender == address(this), "Only governance can set power");
        votingPower[account] = amount;
    }

    function createProposal(
        string calldata description,
        address target
    ) external onlyTokenHolder {
        proposalCount++;
        uint256 proposalId = proposalCount;
        uint256 startTime = block.timestamp;
        uint256 endTime = startTime + 7 days;

        Proposal storage newProposal = proposals[proposalId];
        newProposal.id = proposalId;
        newProposal.proposer = msg.sender;
        newProposal.description = description;
        newProposal.target = target;
        newProposal.startTime = startTime;
        newProposal.endTime = endTime;
        newProposal.yesVotes = 0;
        newProposal.noVotes = 0;
        newProposal.executed = false;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            description,
            target,
            startTime,
            endTime
        );
    }

    function vote(uint256 proposalId, bool support) external onlyTokenHolder {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        require(block.timestamp >= proposal.startTime, "Voting not started");
        require(block.timestamp <= proposal.endTime, "Voting ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");

        uint256 weight = votingPower[msg.sender];
        proposal.hasVoted[msg.sender] = true;

        if (support) {
            proposal.yesVotes += weight;
        } else {
            proposal.noVotes += weight;
        }

        emit Voted(proposalId, msg.sender, support, weight);
    }

    function executeProposal(uint256 proposalId) external {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        require(block.timestamp > proposal.endTime, "Voting still active");
        require(!proposal.executed, "Already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        proposal.executed = true;

        (bool success, ) = proposal.target.call("");
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function getProposalVotes(
        uint256 proposalId
    ) external view returns (uint256 yesVotes, uint256 noVotes) {
        Proposal storage proposal = proposals[proposalId];
        return (proposal.yesVotes, proposal.noVotes);
    }

    function hasVoted(
        uint256 proposalId,
        address voter
    ) external view returns (bool) {
        Proposal storage proposal = proposals[proposalId];
        return proposal.hasVoted[voter];
    }
}
