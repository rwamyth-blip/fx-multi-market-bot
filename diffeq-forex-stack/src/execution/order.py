from dataclasses import dataclass
@dataclass
class Order:
 symbol:str; action:str; size:float; price:float
