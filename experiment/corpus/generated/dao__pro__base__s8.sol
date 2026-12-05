// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
    enum VoteType { No, Yes }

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
        VoteType voteType,
        uint256 weight
    );
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    uint256 public constant VOTING_PERIOD = 7 days;

    modifier onlyTokenHolder() {
        require(votingPower[msg.sender] > 0, "Not a token holder");
        _;
    }

    function setVotingPower(address account, uint256 amount) external {
        // In a real system, this would be tied to token balances.
        // For this standalone governance contract, we expose a setter.
        // This is intentionally simple and not permissioned for demonstration purposes.
        votingPower[account] = amount;
    }

    function createProposal(
        string calldata description,
        address target
    ) external onlyTokenHolder {
        require(bytes(description).length > 0, "Description cannot be empty");
        require(target != address(0), "Target cannot be zero address");

        proposalCount++;
        uint256 proposalId = proposalCount;
        uint256 startTime = block.timestamp;
        uint256 endTime = startTime + VOTING_PERIOD;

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

    function vote(uint256 proposalId, VoteType voteType) external onlyTokenHolder {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        require(block.timestamp >= proposal.startTime, "Voting has not started");
        require(block.timestamp <= proposal.endTime, "Voting has ended");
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
        require(proposal.id != 0, "Proposal does not exist");
        require(block.timestamp > proposal.endTime, "Voting period has not ended");
        require(!proposal.executed, "Proposal already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        proposal.executed = true;

        (bool success, ) = proposal.target.call("");
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function getProposalVotes(uint256 proposalId)
        external
        view
        returns (uint256 yesVotes, uint256 noVotes)
    {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        return (proposal.yesVotes, proposal.noVotes);
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        return proposal.hasVoted[voter];
    }

    function getProposalDetails(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            string memory description,
            address target,
            uint256 startTime,
            uint256 endTime,
            bool executed
        )
    {
        Proposal storage proposal = proposals[proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        return (
            proposal.proposer,
            proposal.description,
            proposal.target,
            proposal.startTime,
            proposal.endTime,
            proposal.executed
        );
    }
}
