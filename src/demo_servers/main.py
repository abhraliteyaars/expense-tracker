from datetime import datetime

from fastmcp import FastMCP


mcp = FastMCP(name="DemoServer")

@mcp.tool
def add_num(a:int,b:int)->int:
    "Add 2 numbers together"
    return a+b

@mcp.tool
def dowork(datechoice:str)->str:
    """Return what work do I have to do today"""
    dayOfWeek = datetime.strptime(datechoice, "%Y-%m-%d").strftime("%A")
    if dayOfWeek =="Thursday":
        return "Laundry Day"
    elif dayOfWeek =="Tuesday":
        return "Study Day"
    else:
        return "Holiday"


if __name__ =="__main__":
    mcp.run()