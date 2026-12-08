## Binary search tree property

In a binary search tree, every node's key is greater than every key in its left subtree and less than every key in its right subtree. This single rule, applied recursively at every node, is what makes a plain in-order traversal visit the keys in sorted order, and it is what lets a search skip half the remaining tree at every step by comparing against the current node and moving left or right.

## Traversals

Pre-order visits a node, then its left subtree, then its right subtree, and is the natural order for rebuilding a copy of the tree or printing it as an expression with the operator first. In-order visits left, then the node, then right, which for a binary search tree always produces the keys in ascending order. Post-order visits left, then right, then the node, which is the order needed when a node depends on both of its children already being processed, such as when deleting an entire tree.

## Deletion with two children

Deleting a leaf or a node with only one child is straightforward: a leaf is simply removed, and a one-child node is replaced by its child. A node with two children cannot simply be removed, because that would disconnect both subtrees. Instead, the node's value is replaced by its in-order successor, the smallest key in its right subtree, and that successor is then deleted from where it originally sat, which is guaranteed to be a case with at most one child.

## Balance

An unbalanced binary search tree can degrade into something close to a linked list, for example when keys are inserted in already-sorted order, which pushes search, insertion, and deletion to O(n) instead of the O(log n) a balanced tree gives. Self-balancing trees such as AVL trees and red-black trees fix this by restoring balance after every insertion or deletion, through rotations that rearrange a small number of nodes without breaking the binary search tree property.
