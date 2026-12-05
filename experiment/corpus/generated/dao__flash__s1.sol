// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IERC20 {
    function balanceOf(address account) external view returns (uint256);
}

contract Governance {
    struct Proposal {
        address proposer;
        string description;
        address target;
        bytes data;
        uint256 createdAt;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public constant MINIMUM_TO_PROPOSE = 1;

    IERC20 public immutable token;

    Proposal[] public proposals;

    event ProposalCreated(uint256 indexed proposalId, address indexed proposer, string description, address target);
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    constructor(address _token) {
        require(_token != address(0), "Invalid token");
        token = IERC20(_token);
    }

    function proposalCount() external view returns (uint256) {
        return proposals.length;
    }

    function createProposal(string calldata description, address target, bytes calldata data) external returns (uint256) {
        require(target != address(0), "Invalid target");
        require(token.balanceOf(msg.sender) >= MINIMUM_TO_PROPOSE, "Insufficient tokens");

        proposals.push();
        uint256 proposalId = proposals.length - 1;
        Proposal storage p = proposals[proposalId];
        p.proposer = msg.sender;
        p.description = description;
        p.target = target;
        p.data = data;
        p.createdAt = block.timestamp;
        p.executed = false;

        emit ProposalCreated(proposalId, msg.sender, description, target);
        return proposalId;
    }

    function vote(uint256 proposalId, bool support) external {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(block.timestamp < p.createdAt + VOTING_PERIOD, "Voting closed");
        require(!p.hasVoted[msg.sender], "Already voted");

        uint256 weight = token.balanceOf(msg.sender);
        require(weight > 0, "No voting power");

        p.hasVoted[msg.sender] = true;
        if (support) {
            p.yesVotes += weight;
        } else {
            p.noVotes += weight;
        }

        emit VoteCast(proposalId, msg.sender, support);
    }

    function execute(uint256 proposalId) external {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(!p.executed, "Already executed");
        require(block.timestamp >= p.createdAt + VOTING_PERIOD, "Voting not ended");
        require(p.yesVotes > p.noVotes, "Proposal failed");

        p.executed = true;

        (bool success, ) = p.target.call(p.data);
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function getProposal(uint256 proposalId) external view returns (
        address proposer,
        string memory description,
        address target,
        bytes memory data,
        uint256 createdAt,
        uint256 yesVotes,
        uint256 noVotes,
        bool executed
    ) {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        return (p.proposer, p.description, p.target, p.data, p.createdAt, p.yesVotes, p.noVotes, p.executed);
    }
}
