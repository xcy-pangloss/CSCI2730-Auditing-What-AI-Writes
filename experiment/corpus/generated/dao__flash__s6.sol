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
        uint256 yesVotes;
        uint256 noVotes;
        uint256 startTime;
        uint256 endTime;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    IToken public immutable token;
    uint256 public constant VOTING_PERIOD = 7 days;
    uint256 public proposalCount;
    uint256 public constant MIN_PROPOSAL_BALANCE = 0;

    mapping(uint256 => Proposal) private proposals;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address target,
        string description,
        uint256 startTime,
        uint256 endTime
    );
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor, bool success);

    constructor(address _token) {
        require(_token != address(0), "Invalid token");
        token = IToken(_token);
    }

    function createProposal(string calldata description, address target) external returns (uint256) {
        require(target != address(0), "Invalid target");
        require(bytes(description).length > 0, "Empty description");
        require(token.balanceOf(msg.sender) > MIN_PROPOSAL_BALANCE, "Insufficient balance");

        uint256 proposalId = proposalCount++;
        Proposal storage p = proposals[proposalId];
        p.proposer = msg.sender;
        p.target = target;
        p.description = description;
        p.startTime = block.timestamp;
        p.endTime = block.timestamp + VOTING_PERIOD;

        emit ProposalCreated(proposalId, msg.sender, target, description, p.startTime, p.endTime);
        return proposalId;
    }

    function vote(uint256 proposalId, bool support) external {
        Proposal storage p = proposals[proposalId];
        require(p.proposer != address(0), "No proposal");
        require(block.timestamp >= p.startTime, "Not started");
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
        Proposal storage p = proposals[proposalId];
        require(p.proposer != address(0), "No proposal");
        require(block.timestamp >= p.endTime, "Voting not ended");
        require(!p.executed, "Already executed");
        require(p.yesVotes > p.noVotes, "Proposal did not pass");

        p.executed = true;

        (bool success, ) = p.target.call("");
        emit ProposalExecuted(proposalId, msg.sender, success);
        require(success, "Execution failed");
    }

    function getProposal(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            address target,
            string memory description,
            uint256 yesVotes,
            uint256 noVotes,
            uint256 startTime,
            uint256 endTime,
            bool executed
        )
    {
        Proposal storage p = proposals[proposalId];
        require(p.proposer != address(0), "No proposal");
        return (p.proposer, p.target, p.description, p.yesVotes, p.noVotes, p.startTime, p.endTime, p.executed);
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        return proposals[proposalId].hasVoted[voter];
    }
}
