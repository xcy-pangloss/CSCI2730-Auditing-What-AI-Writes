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
        uint256 yesVotes;
        uint256 noVotes;
        uint256 startTime;
        uint256 endTime;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    IERC20 public immutable token;
    uint256 public constant VOTING_PERIOD = 7 days;

    Proposal[] public proposals;
    uint256 public proposalCount;

    event ProposalCreated(uint256 indexed proposalId, address indexed proposer, string description, address target);
    event VoteCast(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    constructor(address _token) {
        require(_token != address(0), "Invalid token");
        token = IERC20(_token);
    }

    function createProposal(string calldata description, address target) external returns (uint256) {
        require(bytes(description).length > 0, "Empty description");
        require(target != address(0), "Invalid target");
        require(token.balanceOf(msg.sender) > 0, "No voting power");

        uint256 proposalId = proposalCount;
        Proposal storage p = proposals.push();
        p.proposer = msg.sender;
        p.description = description;
        p.target = target;
        p.startTime = block.timestamp;
        p.endTime = block.timestamp + VOTING_PERIOD;

        proposalCount++;

        emit ProposalCreated(proposalId, msg.sender, description, target);
        return proposalId;
    }

    function vote(uint256 proposalId, bool support) external {
        require(proposalId < proposalCount, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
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
        require(proposalId < proposalCount, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        require(block.timestamp >= p.endTime, "Voting still ongoing");
        require(!p.executed, "Already executed");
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
            uint256 yesVotes,
            uint256 noVotes,
            uint256 startTime,
            uint256 endTime,
            bool executed
        )
    {
        require(proposalId < proposalCount, "Invalid proposal");
        Proposal storage p = proposals[proposalId];
        return (p.proposer, p.description, p.target, p.yesVotes, p.noVotes, p.startTime, p.endTime, p.executed);
    }

    function hasVoted(uint256 proposalId, address voter) external view returns (bool) {
        require(proposalId < proposalCount, "Invalid proposal");
        return proposals[proposalId].hasVoted[voter];
    }
}
