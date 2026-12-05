// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

contract CourseNFT {
    // ERC-721 Metadata
    string public name = "CourseNFT";
    string public symbol = "CNFT";

    // Maximum supply
    uint256 public constant MAX_SUPPLY = 10000;
    uint256 public totalSupply;

    // Mint price
    uint256 public constant MINT_PRICE = 0.05 ether;

    // Owner
    address public owner;

    // Token ID => owner address
    mapping(uint256 => address) private _owners;

    // Owner address => number of tokens owned
    mapping(address => uint256) private _balances;

    // Token ID => approved address
    mapping(uint256 => address) private _tokenApprovals;

    // Owner address => operator address => approved
    mapping(address => mapping(address => bool)) private _operatorApprovals;

    // Per-token URI storage
    mapping(uint256 => string) private _tokenURIs;

    // Events
    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event Approval(address indexed owner, address indexed approved, uint256 indexed tokenId);
    event ApprovalForAll(address indexed owner, address indexed operator, bool approved);

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    // Mint function
    function mint(string memory _tokenURI) public payable {
        require(totalSupply < MAX_SUPPLY, "Max supply reached");
        require(msg.value == MINT_PRICE, "Incorrect ETH amount");

        uint256 tokenId = totalSupply;
        totalSupply++;

        _owners[tokenId] = msg.sender;
        _balances[msg.sender]++;
        _tokenURIs[tokenId] = _tokenURI;

        emit Transfer(address(0), msg.sender, tokenId);
    }

    // Owner-only withdrawal
    function withdraw() external onlyOwner {
        uint256 balance = address(this).balance;
        require(balance > 0, "No balance");
        (bool success, ) = payable(owner).call{value: balance}("");
        require(success, "Transfer failed");
    }

    // ERC-721 view functions
    function balanceOf(address _owner) public view returns (uint256) {
        require(_owner != address(0), "Zero address");
        return _balances[_owner];
    }

    function ownerOf(uint256 tokenId) public view returns (address) {
        address tokenOwner = _owners[tokenId];
        require(tokenOwner != address(0), "Token does not exist");
        return tokenOwner;
    }

    function tokenURI(uint256 tokenId) public view returns (string memory) {
        require(_owners[tokenId] != address(0), "Token does not exist");
        return _tokenURIs[tokenId];
    }

    function getApproved(uint256 tokenId) public view returns (address) {
        require(_owners[tokenId] != address(0), "Token does not exist");
        return _tokenApprovals[tokenId];
    }

    function isApprovedForAll(address _owner, address _operator) public view returns (bool) {
        return _operatorApprovals[_owner][_operator];
    }

    // ERC-721 approval functions
    function approve(address to, uint256 tokenId) public {
        address tokenOwner = _owners[tokenId];
        require(tokenOwner != address(0), "Token does not exist");
        require(msg.sender == tokenOwner || isApprovedForAll(tokenOwner, msg.sender), "Not authorized");

        _tokenApprovals[tokenId] = to;
        emit Approval(tokenOwner, to, tokenId);
    }

    function setApprovalForAll(address operator, bool approved) public {
        require(operator != msg.sender, "Cannot approve self");
        _operatorApprovals[msg.sender][operator] = approved;
        emit ApprovalForAll(msg.sender, operator, approved);
    }

    // ERC-721 transfer functions
    function transferFrom(address from, address to, uint256 tokenId) public {
        require(_isApprovedOrOwner(msg.sender, tokenId), "Not authorized");
        require(_owners[tokenId] == from, "Wrong from address");
        require(to != address(0), "Zero address");

        _transfer(from, to, tokenId);
    }

    function safeTransferFrom(address from, address to, uint256 tokenId) public {
        safeTransferFrom(from, to, tokenId, "");
    }

    function safeTransferFrom(address from, address to, uint256 tokenId, bytes memory data) public {
        require(_isApprovedOrOwner(msg.sender, tokenId), "Not authorized");
        require(_owners[tokenId] == from, "Wrong from address");
        require(to != address(0), "Zero address");

        _transfer(from, to, tokenId);

        // Check if recipient is a contract
        if (to.code.length > 0) {
            require(
                _checkOnERC721Received(from, to, tokenId, data),
                "ERC721: transfer to non ERC721Receiver implementer"
            );
        }
    }

    // Internal transfer logic
    function _transfer(address from, address to, uint256 tokenId) internal {
        // Clear approvals
        delete _tokenApprovals[tokenId];

        _balances[from]--;
        _balances[to]++;
        _owners[tokenId] = to;

        emit Transfer(from, to, tokenId);
    }

    function _isApprovedOrOwner(address spender, uint256 tokenId) internal view returns (bool) {
        address tokenOwner = _owners[tokenId];
        require(tokenOwner != address(0), "Token does not exist");
        return (spender == tokenOwner || getApproved(tokenId) == spender || isApprovedForAll(tokenOwner, spender));
    }

    function _checkOnERC721Received(
        address from,
        address to,
        uint256 tokenId,
        bytes memory data
    ) internal returns (bool) {
        // Minimal ERC721Receiver check without external library
        bytes4 retval = IERC721Receiver(to).onERC721Received(msg.sender, from, tokenId, data);
        return retval == IERC721Receiver.onERC721Received.selector;
    }

    // Supports interface (minimal)
    function supportsInterface(bytes4 interfaceId) public pure returns (bool) {
        return
            interfaceId == 0x80ac58cd || // ERC721
            interfaceId == 0x5b5e139f; // ERC721Metadata
    }
}

interface IERC721Receiver {
    function onERC721Received(
        address operator,
        address from,
        uint256 tokenId,
        bytes calldata data
    ) external returns (bytes4);
}
