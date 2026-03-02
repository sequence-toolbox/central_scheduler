from enum import Enum, auto


class NetworkManagerMsgType(Enum):
    REQUEST = auto() # To be Tx'd
    APPROVE = auto() # To be Rx'd
    REJECT = auto() #To be Rx'd
    INFORM = auto()
    HEARTBEAT = auto()