// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

interface IToken {
    function balanceOf(address account) external view returns (uint256);
}

contract Governance {
    struct Proposal {
        address proposer;
        address target;
        string description;
        uint256 startTime;
        uint256 endTime;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    IToken public immutable token;
    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public constant MIN_PROPOSAL_BALANCE = 1;

    Proposal[] private proposals;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address indexed target,
        string description,
        uint256 startTime,
        uint256 endTime
    );
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor, bool success, bytes returnData);

    constructor(address tokenAddress) {
        require(tokenAddress != address(0), "Invalid token");
        token = IToken(tokenAddress);
    }

    function proposalCount() external view returns (uint256) {
        return proposals.length;
    }

    function getProposal(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            address target,
            string memory description,
            uint256 startTime,
            uint256 endTime,
            uint256 yesVotes,
            uint256 noVotes,
            bool executed
        )
    {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        return (
            p.proposer,
            p.target,
            p.description,
            p.startTime,
            p.endTime,
            p.yesVotes,
            p.noVotes,
            p.executed
        );
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        require(proposalId < proposals.length, "Invalid proposal");
        return proposals[proposalId].hasVoted[voter];
    }

    function createProposal(string calldata description, address target) external returns (uint256 proposalId) {
        require(target != address(0), "Invalid target");
        require(bytes(description).length > 0, "Empty description");
        require(token.balanceOf(msg.sender) >= MIN_PROPOSAL_BALANCE, "Insufficient token balance");

        uint256 startTime = block.timestamp;
        uint256 endTime = startTime + VOTING_PERIOD;

        proposals.push();
        proposalId = proposals.length - 1;
        Proposal storage p = proposals[proposalId];
        p.proposer = msg.sender;
        p.target = target;
        p.description = description;
        p.startTime = startTime;
        p.endTime = endTime;

        emit ProposalCreated(proposalId, msg.sender, target, description, startTime, endTime);
    }

    function vote(uint256 proposalId, bool support) external {
        require(proposalId < proposals.length, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(block.timestamp >= p.startTime, "Voting not started");
        require(block.timestamp < p.endTime, "Voting ended");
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
        require(block.timestamp >= p.endTime, "Voting not ended");
        require(!p.executed, "Already executed");
        require(p.yesVotes > p.noVotes, "Proposal did not pass");

        p.executed = true;

        (bool success, bytes memory returnData) = p.target.call("");
        emit ProposalExecuted(proposalId, msg.sender, success, returnData);
        require(success, "Execution failed");
    }
}
