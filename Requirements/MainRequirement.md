# General context

We are build a new programmation langage, that we will call GUBID.

The main objective is to have a programmation langage for machines, it will never be coded by humans.
We must target optimization of the resulting programms and never easiness to code.

The other target is to build a way to program that will help machines to code better and to understand an existing code quickly with a wider vision of all what a code is doing even if the code is large.

The last point is that coding should not waste time to search where to write the code. It is after (at compilatyion for instance) that code may be order but never when written.

The langage will come with an helper to read and enhance the code.

# Mandatory requirements

1. Always keep and maintain a comprehensive description of how to code and all features (see that as a larg skill to be passed to an agentic coding tool)
2. Always keep and maintain a comprehensive description of how the langage is built, the decisions taken and points waiting to be taken into account
3. Always use free technologies. It should be free to use and at the end to commercialized what is done with them.
4. Always target ability to run on all computers and OS (Windows, Linux, macOS, ...). We will also target WebAssembly but this can be at a second stage.
5. Once the work is advanced enought to have the coding helper, always maintain it.

# Libraries

Added by the user on 2026-12-31: at some point GUBID must have a graphic library
as wide and complex as Qt, free to use and to distribute. Its plan is
[GraphicsLibrary.md](../Human-AI/GraphicsLibrary.md).

# First idea

I want the code to be a dataabase. It is not files but few tables. We will call them the "code tables" or CT

Here is the first list of the code tables (we will add some while building the langage):
1. Meta Data CT: This table is the first to be read. Itshould remain very small and contain informations either for compiler, machine willing to understand/update the code and for external users of the code
2. Raw Code CT: This is the main table in which the code is.
3. Constant Code CTs (there are as mainy as types): This is where constants are stored


The main principle is that everything is in the Raw Code CT which has a ID primary key.
So everything (function, variable, block, constants, etc...) can be seen as an ID.
And there is no "name" for them, as it is not meant to be read by humans, everything has an ID and no string name, never.

We won't do object-oriented programation for now.

## Code Tables

### Meta Data CT

For now, lets say you can input in there all the meta data you think useful.
What is mandatory is that it contains :
- The ID of the unique function to launch when the code is executed (the equivalent of "main" function, but it is a mandatory ID inputed in the metadata and that can changed when the code is enhanced)
- The list of IDs of functions visible "outside" of the code (explicit declaration of "public" functions when the code is used as a libraty, this is important for the compilation toolchain optimization)

### Raw Code CT

This table will be the large table with the very code.

For now I'm thinking of those columns:
- ID: Unique primary key
- Type: Identifier of the type of the line in the table, ii is wider than variable type. A block is a line in the table, wo Block is a type, a function prototype also, a contant int also, and lot more. We willl see that in detail.
For optimization the Type can be an int and the langage will know what it represents
- Parent: ID of the parent. This can be for a function call the block it is in, for a argument list the function prototype it is in and many other things we'll see later
- Order: the position of the line in the parent. One of the first feature of a coding helper will be the ability to "shift" order (by multiplying by 10 for instance, to have the ability to add lines between existing ones).
- Intention: A large string describing the intention of the line. I inpupt it in this table but we can think of a dedicated table for it. It will be used for some search for understanding the code (see that as doc string but placed aside lines instead of commment lines above or below the code)
- Activated: boolean default being true. This is to have the ability to "comment code". Instead of having comments and code desactivation while keeping it, we have well spitted solutions with the intention string and the activated boolean.


To be more understandable, we will code each row of the raw code CT a "raw node".

### Constant Code CTs

For each available variable basic types we have a table of keys/values th ekey being the ID of the Raw Code CT.


## How it works

The  Raw Code CT must be seen as a tree. It's not far from a AST but more generic.
You can go downstream the tree until real atomic parts.
For instance, to illustrate, a variable definition of type int is a row of type variable definition. With a row of type int with parent being the ID of the variable definition.

Note than when i write that a row is child of another row, this mean it has as parent ID the ID of the row it is the child.

Also, note that there will never be operators. Has the code is not to be read by human, it will always be functions.




More precisely, here is a list of the first types:
- Built-In Type: This is the type of the basic types (the ints types, floats, dates, string, etc... all the classic basic types).
The first rows of the raw code CT are hard coded and are all the build-in type types with their IDs being known by the compilation toolchain. (so in fact it can even be not within the table has we will know that the raw node 1 is the built-in type int32, for instance. But we can also keep it so that it is nice). To avoid any issues when the langage is enhance, keep a very large range of protected first IDs.
- Built-In functions: Same logic than the Built-In types. Hard coded IDs for basic functions. Also keep a large range of protected IDs.
- UnionedType: An unionedType has at least one child with no limits on number of children. They represent a list of several types, they will be used to allow several types for fucntion arguments or return types.
We can use the UnionType to set which types are acceptable as conditions for IfThenElse, or second child for variable assignement (if we want to limit this).
- Block: this type represents a list of other rows, which will have as parent ID the ID of the block, and that must be interpreted in the ascending order of their order value.
- Variable: The child of the variable begin its type.
- Variable definition: This define a variable (the variable itself being the child row). Its position (it is determine using the order, it gives the position within the parent block or equivalent) will give its definition range.
- Variable assignement: This raw node as 2 child, the child of order 0 must be a variable raw node and the child of order 1 is either a function call or a variable or a constant (this list can be enlarge, for instance we can add a function definition node as we can allow variable to store a reference to a function).
- Pointer: The langage will explicitely declare pointers. A pointer's only child is the type ID of the variable it is pointing on. It can be another pointer ID.
- Some pointer asociated types: There is a pointer definition type, with child being a pointer. And a same logic for pointer assigment than for variable assignment.
- Argument definition: has ne child, which is its type (can be UnionedType)
- Argument: takes 2 child, an argument definition and a value
- Argument Definitions List: takes several child, each one being an argument definition
- ArgumentList: takes several child, each one being an argument (can have no child, each function call takes an argument list, we can hardcode the ID of the empty argument list)
- Return definition: has ne child, which is its type (can be UnionedType)
- Return: takes 2 child, an Return definition and a value
- Return Definitions List: takes several child, each one being an Return definition
- ReturnList: takes several child, each one being an Return (can have no child, each function call takes an Return list, we can hardcode the ID of the empty Return list)
- Function Prototype: takes 2 child, the first being the return definitions list, the second the argument definitions list
- Ghost Function: I takes one child which is the prototype. A ghost function is a function that the coder won't implements. It will be the compiler toolchain that will do but it must be created to be referenced.
The first use case of ghost function is the return function of a function. It is defined, with the good signature, but not implemented by the coder. Within the function execution block it is called (so the coder need to create it to have is ID).
- Function Definition : takes 3 children.
	- 1 function prototype: the function signature
	- 1 execution block: the implementation of the function
	- 1 one ghost function: the return function. Is signature must be as arg the expected return type of the function and as return type whatever you think usefull to get from this function.
- Function call: Takes 2 child : A function definition and an argument list
- Structure: Like argument and return lists... in fact we may define th structure type and use it for arguments and returns...


In the built-in functions, in addition of the classic ones, there are some langage feature that is not usually seen as functions:
- EvaluateBool: The function that takes one argument and return a boolean.
- IfThenElse: A function that takes 3 arguments:
	- the condition, that will be evaluate with the EvaluateBool function.
	- The second is a block, executed if the condition is true
	- and the third is a block, executed if the condition is evaluated to false.
- For: takes 6 args, 3 blocks and one condition and 2 functions:
	- the before loop block : what is executed at the beginning (in usual laangage the var i=0 part)
	- the after-each-loop block: what is executed after each loop (the i++)
	- the condition: what will be evaluated 
	- The each-loop block: the block executed for each loop.
	- A Break ghost function
	- A Continue ghost function
- While : takes 4 args (1 condition, 1 block, 1 beak ghost function and 1 continue ghost function) doing the classic while feature
- TryCatchFinaly: a 3 args function (3 blocks) doing the try catch feature.
- The and, or, not and other boolean classic functions
- The lessThan, GreaterThan and other functions of this kind
- basic arithmetics function: Add, Substract , Multiply, Divided, .... There is no precedence to be implemented. There are no operators, everything is functions and so the order in which to apply things is explicitelty written by the way teh functions are called.


  
