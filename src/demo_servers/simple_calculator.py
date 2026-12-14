#this is to demo local server
from fastmcp import FastMCP

mcp = FastMCP("Simple calculator")

@mcp.tool
def main(a:int,b:int,operation:str) ->float|None:
    if (operation=='add'):
        return a+b

    elif (operation=='sub'):
        return abs(a-b)

    elif (operation=='prod'):
        return a*b

    elif (operation=='div'):
        return a/b

    else:
        return(None)

if __name__ == "__main__":
    mcp.run(transport='stdio')