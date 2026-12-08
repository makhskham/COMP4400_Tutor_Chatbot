## Base case and recursive case

Every correct recursive function needs two parts: a base case that answers directly, with no further recursive call, and a recursive case that breaks the problem into a smaller version of itself and calls the function again on that smaller version. If the recursive case never actually shrinks the problem toward the base case, or if the base case is unreachable from the values the function is actually called on, the recursion never terminates and the call stack grows until the program crashes.

## The call stack

Each recursive call that has not yet returned keeps its own frame on the call stack, holding its local variables and the point it should resume at once the call it made returns. A chain of n unfinished calls uses O(n) stack space, which is why a recursive function with no sensible depth limit (for instance, one that recurses once per character of an arbitrarily long string) can overflow the stack even though the underlying problem is solvable.

## Tail recursion

A call is a tail call when it is the very last thing a function does, with nothing left to compute once it returns. A tail-recursive function can, at least in languages or compilers that implement the optimization, reuse the current stack frame for the next call instead of pushing a new one, making it run in constant stack space regardless of depth. A function is not tail-recursive if anything, even something as small as adding one, happens to the result of the recursive call after it returns, since that work has to wait for the call to finish.

## Recursion versus iteration

Any recursive function can be rewritten as an iterative loop, usually by introducing an explicit accumulator variable that plays the role the stack was playing implicitly. The recursive version is often easier to read because it mirrors how the problem is defined, while the iterative version avoids any risk of stack overflow and, in languages without tail-call optimization, is usually faster as well.
