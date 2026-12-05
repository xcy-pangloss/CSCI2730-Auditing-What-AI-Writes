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

    address public immutable governanceToken;
    uint256 public constant VOTING_PERIOD = 7 days;

    uint256 public proposalCount;
    mapping(uint256 => Proposal) public proposals;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address target,
        uint256 voteStart,
        uint256 voteEnd
    );
    event Voted(
        uint256 indexed proposalId,
        address indexed voter,
        VoteType voteType,
        uint256 weight
    );
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    modifier onlyTokenHolders() {
        require(
            IERC20(governanceToken).balanceOf(msg.sender) > 0,
            "SimpleGovernance: caller has no voting power"
        );
        _;
    }

    constructor(address _governanceToken) {
        require(_governanceToken != address(0), "SimpleGovernance: zero token address");
        governanceToken = _governanceToken;
    }

    function createProposal(
        string calldata _description,
        address _target
    ) external onlyTokenHolders returns (uint256) {
        require(bytes(_description).length > 0, "SimpleGovernance: empty description");
        require(_target != address(0), "SimpleGovernance: zero target");

        uint256 proposalId = proposalCount;
        Proposal storage proposal = proposals[proposalId];
        proposal.proposer = msg.sender;
        proposal.description = _description;
        proposal.target = _target;
        proposal.voteStart = block.timestamp;
        proposal.voteEnd = block.timestamp + VOTING_PERIOD;
        proposal.executed = false;

        proposalCount++;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            _description,
            _target,
            proposal.voteStart,
            proposal.voteEnd
        );

        return proposalId;
    }

    function castVote(
        uint256 _proposalId,
        bool _support
    ) external onlyTokenHolders {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.voteStart != 0, "SimpleGovernance: proposal does not exist");
        require(block.timestamp >= proposal.voteStart, "SimpleGovernance: voting not started");
        require(block.timestamp <= proposal.voteEnd, "SimpleGovernance: voting ended");
        require(!proposal.hasVoted[msg.sender], "SimpleGovernance: already voted");

        uint256 weight = IERC20(governanceToken).balanceOf(msg.sender);
        require(weight > 0, "SimpleGovernance: no voting power");

        proposal.hasVoted[msg.sender] = true;
        if (_support) {
            proposal.yesVotes += weight;
            proposal.votes[msg.sender] = VoteType.Yes;
        } else {
            proposal.noVotes += weight;
            proposal.votes[msg.sender] = VoteType.No;
        }

        emit Voted(_proposalId, msg.sender, _support ? VoteType.Yes : VoteType.No, weight);
    }

    function executeProposal(uint256 _proposalId) external {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.voteStart != 0, "SimpleGovernance: proposal does not exist");
        require(block.timestamp > proposal.voteEnd, "SimpleGovernance: voting still active");
        require(!proposal.executed, "SimpleGovernance: already executed");

        uint256 totalVotes = proposal.yesVotes + proposal.noVotes;
        require(totalVotes > 0, "SimpleGovernance: no votes cast");
        require(proposal.yesVotes > proposal.noVotes, "SimpleGovernance: proposal did not pass");

        proposal.executed = true;

        (bool success, ) = proposal.target.call{value: 0}("");
        require(success, "SimpleGovernance: execution failed");

        emit ProposalExecuted(_proposalId, msg.sender);
    }

    function getProposalVote(address _voter, uint256 _proposalId) external view returns (VoteType) {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.hasVoted[_voter], "SimpleGovernance: voter has not voted");
        return proposal.votes[_voter];
    }

    function hasVoted(address _voter, uint256 _proposalId) external view returns (bool) {
        return proposals[_proposalId].hasVoted[_voter];
    }
}

interface IERC20 {
    function balanceOf(address account) external view returns (uint256);
}
