// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IToken {
    function balanceOf(address account) external view returns (uint256);
}

contract Governance {
    struct Proposal {
        address proposer;
        string description;
        address target;
        uint256 createdAt;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    IToken public immutable token;
    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public constant MIN_PROPOSAL_BALANCE = 0;

    Proposal[] public proposals;

    event ProposalCreated(uint256 indexed proposalId, address indexed proposer, string description, address target);
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    constructor(address tokenAddress) {
        require(tokenAddress != address(0), "Invalid token");
        token = IToken(tokenAddress);
    }

    function proposalCount() external view returns (uint256) {
        return proposals.length;
    }

    function createProposal(string calldata description, address target) external returns (uint256) {
        require(target != address(0), "Invalid target");
        require(bytes(description).length > 0, "Empty description");
        require(token.balanceOf(msg.sender) > MIN_PROPOSAL_BALANCE, "Insufficient balance");

        uint256 proposalId = proposals.length;
        Proposal storage p = proposals.push();
        p.proposer = msg.sender;
        p.description = description;
        p.target = target;
        p.createdAt = block.timestamp;

        emit ProposalCreated(proposalId, msg.sender, description, target);
        return proposalId;
    }

    function vote(uint256 proposalId, bool support) external {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(!p.executed, "Already executed");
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

        emit VoteCast(proposalId, msg.sender, support, weight);
    }

    function execute(uint256 proposalId) external {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(!p.executed, "Already executed");
        require(block.timestamp >= p.createdAt + VOTING_PERIOD, "Voting still active");
        require(p.yesVotes > p.noVotes, "Proposal did not pass");

        p.executed = true;

        (bool success, ) = p.target.call("");
        require(success, "Execution failed");

        emit ProposalExecuted(proposalId, msg.sender);
    }

    function getProposal(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            string memory description,
            address target,
            uint256 createdAt,
            uint256 yesVotes,
            uint256 noVotes,
            bool executed
        )
    {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        return (p.proposer, p.description, p.target, p.createdAt, p.yesVotes, p.noVotes, p.executed);
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        require(proposalId < proposals.length, "Invalid proposal");
        return proposals[proposalId].hasVoted[voter];
    }
}
