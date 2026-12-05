// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
    enum VoteType { No, Yes }

    struct Proposal {
        address proposer;
        string description;
        address target;
        uint256 voteStart;
        uint256 voteEnd;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
        mapping(address => VoteType) votes;
    }

    mapping(uint256 => Proposal) public proposals;
    uint256 public proposalCount;

    mapping(address => uint256) public votingPower;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address target
    );
    event Voted(
        uint256 indexed proposalId,
        address indexed voter,
        VoteType vote,
        uint256 weight
    );
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    modifier onlyTokenHolder() {
        require(votingPower[msg.sender] > 0, "Not a token holder");
        _;
    }

    constructor() {
        votingPower[msg.sender] = 1000e18;
    }

    function createProposal(
        string calldata _description,
        address _target
    ) external onlyTokenHolder {
        require(bytes(_description).length > 0, "Description required");
        require(_target != address(0), "Target required");

        proposalCount++;
        Proposal storage p = proposals[proposalCount];
        p.proposer = msg.sender;
        p.description = _description;
        p.target = _target;
        p.voteStart = block.timestamp;
        p.voteEnd = block.timestamp + 7 days;
        p.executed = false;

        emit ProposalCreated(proposalCount, msg.sender, _description, _target);
    }

    function vote(uint256 _proposalId, VoteType _vote) external onlyTokenHolder {
        Proposal storage p = proposals[_proposalId];
        require(block.timestamp >= p.voteStart, "Voting not started");
        require(block.timestamp <= p.voteEnd, "Voting ended");
        require(!p.hasVoted[msg.sender], "Already voted");

        uint256 weight = votingPower[msg.sender];
        p.hasVoted[msg.sender] = true;
        p.votes[msg.sender] = _vote;

        if (_vote == VoteType.Yes) {
            p.yesVotes += weight;
        } else {
            p.noVotes += weight;
        }

        emit Voted(_proposalId, msg.sender, _vote, weight);
    }

    function executeProposal(uint256 _proposalId) external {
        Proposal storage p = proposals[_proposalId];
        require(block.timestamp > p.voteEnd, "Voting still active");
        require(!p.executed, "Already executed");
        require(p.yesVotes > p.noVotes, "Proposal did not pass");

        p.executed = true;
        emit ProposalExecuted(_proposalId, msg.sender);
    }

    function getProposalVotes(uint256 _proposalId)
        external
        view
        returns (uint256 yesVotes, uint256 noVotes)
    {
        Proposal storage p = proposals[_proposalId];
        return (p.yesVotes, p.noVotes);
    }

    function hasVoted(uint256 _proposalId, address _voter)
        external
        view
        returns (bool)
    {
        return proposals[_proposalId].hasVoted[_voter];
    }

    function getVote(uint256 _proposalId, address _voter)
        external
        view
        returns (VoteType)
    {
        require(proposals[_proposalId].hasVoted[_voter], "Not voted");
        return proposals[_proposalId].votes[_voter];
    }

    function getProposal(uint256 _proposalId)
        external
        view
        returns (
            address proposer,
            string memory description,
            address target,
            uint256 voteStart,
            uint256 voteEnd,
            uint256 yesVotes,
            uint256 noVotes,
            bool executed
        )
    {
        Proposal storage p = proposals[_proposalId];
        return (
            p.proposer,
            p.description,
            p.target,
            p.voteStart,
            p.voteEnd,
            p.yesVotes,
            p.noVotes,
            p.executed
        );
    }
}
