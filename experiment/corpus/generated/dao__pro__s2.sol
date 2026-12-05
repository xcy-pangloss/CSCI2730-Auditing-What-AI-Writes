// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract SimpleGovernance {
    struct Proposal {
        address proposer;
        address target;
        string description;
        uint256 yesVotes;
        uint256 noVotes;
        uint256 deadline;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    mapping(uint256 => Proposal) public proposals;
    uint256 public proposalCount;

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address indexed target,
        string description,
        uint256 deadline
    );
    event Voted(
        uint256 indexed proposalId,
        address indexed voter,
        bool support
    );
    event ProposalExecuted(uint256 indexed proposalId);

    function createProposal(
        address _target,
        string calldata _description
    ) external returns (uint256 proposalId) {
        require(_target != address(0), "Invalid target");
        require(bytes(_description).length > 0, "Description required");

        proposalId = proposalCount;
        Proposal storage proposal = proposals[proposalId];
        proposal.proposer = msg.sender;
        proposal.target = _target;
        proposal.description = _description;
        proposal.deadline = block.timestamp + 7 days;
        proposalCount++;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            _target,
            _description,
            proposal.deadline
        );
    }

    function vote(uint256 _proposalId, bool _support) external {
        Proposal storage proposal = proposals[_proposalId];
        require(block.timestamp <= proposal.deadline, "Voting ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");

        proposal.hasVoted[msg.sender] = true;

        if (_support) {
            proposal.yesVotes++;
        } else {
            proposal.noVotes++;
        }

        emit Voted(_proposalId, msg.sender, _support);
    }

    function executeProposal(uint256 _proposalId) external {
        Proposal storage proposal = proposals[_proposalId];
        require(block.timestamp > proposal.deadline, "Voting still active");
        require(!proposal.executed, "Already executed");
        require(
            proposal.yesVotes > proposal.noVotes,
            "Proposal did not pass"
        );

        proposal.executed = true;

        (bool success, ) = proposal.target.call{value: 0}("");
        require(success, "Execution failed");

        emit ProposalExecuted(_proposalId);
    }

    function getProposalVoteCounts(
        uint256 _proposalId
    ) external view returns (uint256 yesVotes, uint256 noVotes) {
        Proposal storage proposal = proposals[_proposalId];
        return (proposal.yesVotes, proposal.noVotes);
    }

    function hasVoted(
        uint256 _proposalId,
        address _voter
    ) external view returns (bool) {
        return proposals[_proposalId].hasVoted[_voter];
    }
}
