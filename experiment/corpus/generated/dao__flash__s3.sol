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
        bytes data;
        uint256 createdAt;
        uint256 forVotes;
        uint256 againstVotes;
        bool executed;
    }

    IToken public immutable token;
    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public constant MIN_PROPOSAL_BALANCE = 1;

    Proposal[] public proposals;
    mapping(uint256 => mapping(address => bool)) public hasVoted;

    event ProposalCreated(uint256 indexed id, address indexed proposer, string description, address target);
    event VoteCast(uint256 indexed id, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed id);

    constructor(address tokenAddress) {
        require(tokenAddress != address(0), "Invalid token");
        token = IToken(tokenAddress);
    }

    function proposalCount() external view returns (uint256) {
        return proposals.length;
    }

    function createProposal(string calldata description, address target, bytes calldata data) external returns (uint256) {
        require(target != address(0), "Invalid target");
        require(token.balanceOf(msg.sender) >= MIN_PROPOSAL_BALANCE, "Insufficient balance");

        uint256 id = proposals.length;
        proposals.push(Proposal({
            proposer: msg.sender,
            description: description,
            target: target,
            data: data,
            createdAt: block.timestamp,
            forVotes: 0,
            againstVotes: 0,
            executed: false
        }));

        emit ProposalCreated(id, msg.sender, description, target);
        return id;
    }

    function vote(uint256 id, bool support) external {
        require(id < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[id];
        require(block.timestamp < p.createdAt + VOTING_PERIOD, "Voting closed");
        require(!hasVoted[id][msg.sender], "Already voted");

        uint256 weight = token.balanceOf(msg.sender);
        require(weight > 0, "No voting power");

        hasVoted[id][msg.sender] = true;
        if (support) {
            p.forVotes += weight;
        } else {
            p.againstVotes += weight;
        }

        emit VoteCast(id, msg.sender, support, weight);
    }

    function execute(uint256 id) external {
        require(id < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[id];
        require(!p.executed, "Already executed");
        require(block.timestamp >= p.createdAt + VOTING_PERIOD, "Voting ongoing");
        require(p.forVotes > p.againstVotes, "Proposal did not pass");

        p.executed = true;
        (bool success, ) = p.target.call(p.data);
        require(success, "Execution failed");

        emit ProposalExecuted(id);
    }
}
