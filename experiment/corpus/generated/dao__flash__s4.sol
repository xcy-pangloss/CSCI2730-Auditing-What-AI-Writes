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
    uint256 public proposalCount;

    mapping(uint256 => Proposal) private proposals;

    event ProposalCreated(uint256 indexed id, address indexed proposer, string description, address target);
    event VoteCast(uint256 indexed id, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed id, address indexed executor);

    constructor(address tokenAddress) {
        require(tokenAddress != address(0), "Invalid token");
        token = IToken(tokenAddress);
    }

    function createProposal(string calldata description, address target) external returns (uint256) {
        require(target != address(0), "Invalid target");
        require(token.balanceOf(msg.sender) > 0, "No voting power");

        uint256 id = ++proposalCount;
        Proposal storage p = proposals[id];
        p.proposer = msg.sender;
        p.description = description;
        p.target = target;
        p.createdAt = block.timestamp;

        emit ProposalCreated(id, msg.sender, description, target);
        return id;
    }

    function vote(uint256 id, bool support) external {
        Proposal storage p = proposals[id];
        require(p.createdAt != 0, "No proposal");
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

        emit VoteCast(id, msg.sender, support, weight);
    }

    function execute(uint256 id) external {
        Proposal storage p = proposals[id];
        require(p.createdAt != 0, "No proposal");
        require(!p.executed, "Already executed");
        require(block.timestamp >= p.createdAt + VOTING_PERIOD, "Voting ongoing");
        require(p.yesVotes > p.noVotes, "Proposal failed");

        p.executed = true;

        (bool ok, ) = p.target.call("");
        require(ok, "Execution failed");

        emit ProposalExecuted(id, msg.sender);
    }

    function getProposal(uint256 id)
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
        Proposal storage p = proposals[id];
        require(p.createdAt != 0, "No proposal");
        return (p.proposer, p.description, p.target, p.createdAt, p.yesVotes, p.noVotes, p.executed);
    }

    function hasVoted(uint256 id, address voter) external view returns (bool) {
        return proposals[id].hasVoted[voter];
    }
}
