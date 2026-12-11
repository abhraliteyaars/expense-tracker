from fastmcp import FastMCP


mcp = FastMCP(name="DemoServer")

@mcp.tool
def add_num(a:int,b:int)->int:
    "Add 2 numbers together"
    return a+b

if __name__ =="__main__":
    mcp.run()