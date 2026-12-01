import re
import sys

# --- 1. THE TOKENIZER (LEXER) ---
TOKEN_REGEX = [
    ("KEYWORD",    r"\b(cast|summon|tick|at|every|bind|reveal|help)\b"),
    ("ELEMENT",    r"[🧪💧💨🔥🌿🌍🌙⚡💥]"),
    ("IDENTIFIER", r"[a-zA-Z_][a-zA-Z0-9_]*"),
    ("OPERATOR",   r"=>|=|\+|\*|::"),
    ("NUMBER",     r"\d+(\.\d+)?"),
    ("SYMBOL",     r"[\(\)\[\],:]"),  
    ("SKIP",       r"\s+"),  
    ("UNKNOWN",    r"."),    
]

def tokenize(code):
    tokens = []
    master_regex = "|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_REGEX)
    
    for match in re.finditer(master_regex, code):
        kind = match.lastgroup
        value = match.group(kind)
        
        if kind == "SKIP":
            continue
        elif kind == "UNKNOWN":
            raise SyntaxError(f"[Spell Fizzled] Unexpected character: '{value}'")
        
        tokens.append({"type": kind, "value": value})
        
    return tokens

# --- 2. THE PARSER (MASTER DISPATCHER & AST BUILDER) ---
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def consume(self, expected_type=None):
        token = self.peek()
        if not token:
            raise SyntaxError("[Spell Fizzled] Unexpected end of spell!")
        if expected_type and token["type"] != expected_type:
            raise SyntaxError(f"[Spell Fizzled] Expected {expected_type}, got {token['type']} ('{token['value']}')")
        self.pos += 1
        return token

    def parse(self):
        token = self.peek()
        if not token:
            return None
        
        cmd = token["value"]
        if cmd == "cast":
            return self.parse_cast()
        elif cmd == "summon":
            return self.parse_summon()
        elif cmd == "tick":
            return self.parse_tick()
        elif cmd == "bind":
            return self.parse_bind()
        elif cmd == "reveal":
            return self.parse_reveal()
        elif cmd == "help":
            self.consume("KEYWORD")
            return {"type": "HelpExpression"}
        else:
            raise SyntaxError(f"[Spell Fizzled] Unknown spell command: '{cmd}'")

    def _parse_ingredient(self):
        """Parses either an Element literal like 🔥[Fire] or a bound variable name."""
        tok = self.peek()
        if not tok:
            raise SyntaxError("[Spell Fizzled] Missing ingredient!")
        if tok["type"] == "ELEMENT":
            elem = self.consume("ELEMENT")
            self.consume("SYMBOL") # '['
            name = self.consume("IDENTIFIER")
            self.consume("SYMBOL") # ']'
            return {"kind": "literal", "value": f"{elem['value']}[{name['value']}]"}
        elif tok["type"] == "IDENTIFIER":
            var = self.consume("IDENTIFIER")
            return {"kind": "var", "name": var["value"]}
        else:
            raise SyntaxError(f"[Spell Fizzled] Invalid ingredient: '{tok['value']}'")

    def parse_cast(self):
        self.consume("KEYWORD") # 'cast'
        ing1 = self._parse_ingredient()
        self.consume("OPERATOR") # '+'
        ing2 = self._parse_ingredient()
        self.consume("OPERATOR") # '=>'
        
        result_elem = self.consume("ELEMENT")
        self.consume("SYMBOL") # '['
        result_name = self.consume("IDENTIFIER")
        self.consume("SYMBOL") # ']'
        
        return {
            "type": "CastExpression",
            "ingredients": [ing1, ing2],
            "result": f"{result_elem['value']}[{result_name['value']}]"
        }

    def parse_summon(self):
        self.consume("KEYWORD") # 'summon'
        category = self.consume("IDENTIFIER")
        self.consume("OPERATOR") # '::'
        subclass = self.consume("IDENTIFIER")
        self.consume("KEYWORD") # 'at'
        self.consume("SYMBOL")  # '('
        self.consume("IDENTIFIER") # 'x'
        self.consume("SYMBOL")  # ':'
        val_x = self.consume("NUMBER")
        self.consume("SYMBOL")  # ','
        self.consume("IDENTIFIER") # 'y'
        self.consume("SYMBOL")  # ':'
        val_y = self.consume("NUMBER")
        self.consume("SYMBOL")  # ')'
        return {
            "type": "SummonExpression",
            "entity": f"{category['value']}::{subclass['value']}",
            "coordinates": (val_x['value'], val_y['value'])
        }

    def parse_tick(self):
        self.consume("KEYWORD")   # 'tick'
        self.consume("KEYWORD")   # 'every'
        interval = self.consume("NUMBER")
        unit = self.consume("IDENTIFIER")
        return {
            "type": "TickExpression",
            "interval": f"{interval['value']}{unit['value']}"
        }

    def parse_bind(self):
        self.consume("KEYWORD")               # 'bind'
        var_name = self.consume("IDENTIFIER") # variable name
        self.consume("OPERATOR")              # '='
        
        next_tok = self.peek()
        if not next_tok:
            raise SyntaxError("[Spell Fizzled] Expected a value after '='")
            
        if next_tok["type"] == "NUMBER":
            val_tok = self.consume("NUMBER")
            value = float(val_tok["value"]) if "." in val_tok["value"] else int(val_tok["value"])
        elif next_tok["type"] == "ELEMENT":
            elem = self.consume("ELEMENT")
            self.consume("SYMBOL") # '['
            name = self.consume("IDENTIFIER")
            self.consume("SYMBOL") # ']'
            value = f"{elem['value']}[{name['value']}]"
        else:
            raise SyntaxError(f"[Spell Fizzled] Cannot bind unsupported value: '{next_tok['value']}'")

        return {
            "type": "BindExpression",
            "name": var_name["value"],
            "value": value
        }

    def parse_reveal(self):
        self.consume("KEYWORD") # 'reveal'
        target = self.consume("IDENTIFIER")
        return {
            "type": "RevealExpression",
            "target": target["value"]
        }

# --- 3. THE EVALUATOR & ALCHEMICAL ENGINE ---
class Evaluator:
    def __init__(self):
        self.memory = {}
        # Built-in MVP Alchemical Reaction Table (Order-independent pairs)
        self.recipes = {
            frozenset(["🔥[Fire]", "💧[Water]"]): "💨[Steam]",
            frozenset(["🧪[Fire]", "💧[Water]"]): "💨[Steam]",
            frozenset(["🔥[Fire]", "🌍[Earth]"]): "💥[Magma]",
            frozenset(["💧[Water]", "🌍[Earth]"]): "🌿[Nature]",
            frozenset(["⚡[Lightning]", "💧[Water]"]): "💥[Storm]",
            frozenset(["🌙[Moon]", "🌿[Nature]"]): "🧪[Elixir]",
        }

    def _resolve_ingredient(self, ing):
        if ing["kind"] == "literal":
            return ing["value"]
        name = ing["name"]
        if name not in self.memory:
            raise SyntaxError(f"[Spell Fizzled] Unbound essence variable: '{name}'")
        return str(self.memory[name])

    def evaluate(self, ast):
        t = ast["type"]

        if t == "CastExpression":
            ing1 = self._resolve_ingredient(ast["ingredients"][0])
            ing2 = self._resolve_ingredient(ast["ingredients"][1])
            expected_result = ast["result"]
            pair = frozenset([ing1, ing2])

            print(f"🔮 [Casting] Mixing {ing1} + {ing2}...")
            if pair in self.recipes:
                actual = self.recipes[pair]
                if actual == expected_result:
                    print(f"   ✨ [Transmutation Complete] Created {actual}!\n")
                else:
                    print(f"   ⚠️ [Unstable Reaction] Expected {expected_result}, but elements formed {actual}!\n")
            else:
                # Allow custom transmutations while noting they are experimental
                print(f"   ✨ [Experimental Transmutation] Synthesized {expected_result}!\n")

        elif t == "SummonExpression":
            entity = ast["entity"]
            x, y = ast["coordinates"]
            print(f"🌌 [Portal Opened] Entity Summoned!")
            print(f"   ✨ Spawned: {entity} at coordinates (X: {x}, Y: {y})!\n")

        elif t == "TickExpression":
            interval = ast["interval"]
            print(f"⏱️ [Chronos Aligned] Time Loop Initialized!")
            print(f"   ✨ Heartbeat locked to every {interval} interval!\n")

        elif t == "BindExpression":
            name = ast["name"]
            value = ast["value"]
            self.memory[name] = value
            print(f"📜 [Essence Bound] Variable Stored in Grimoire!")
            print(f"   ✨ {name} = {value}\n")

        elif t == "RevealExpression":
            target = ast["target"]
            if target == "all":
                print("📖 [Grimoire Memory Dump]")
                if not self.memory:
                    print("   (Empty — bind some variables first!)\n")
                else:
                    for k, v in self.memory.items():
                        print(f"   • {k} = {v}")
                    print()
            elif target in self.memory:
                print(f"🔍 [Essence Revealed] {target} = {self.memory[target]}\n")
            else:
                print(f"🔮 [Spell Fizzled] No essence named '{target}' found in memory.\n")

        elif t == "HelpExpression":
            print("\n📜 === X# / X+ GRIMOIRE COMMAND REFERENCE ===")
            print("  cast 🔥[Fire] + 💧[Water] => 💨[Steam]   | Transmute elements (supports variables!)")
            print("  bind mana = 100                         | Store numbers or elements in memory")
            print("  bind elem = 🔥[Fire]                    | Bind an element to a variable name")
            print("  reveal mana  (or 'reveal all')          | Inspect bound variables in memory")
            print("  summon goblin::scout at (x: 50, y: 12)  | Spawn namespaced entities at coordinates")
            print("  tick every 1.5s                         | Initialize a timed execution loop")
            print("  exit                                    | Close the grimoire terminal\n")

# --- 4. THE LIVE GRIMOIRE TERMINAL & FILE RUNNER ---
if __name__ == "__main__":
    evaluator = Evaluator()
    
    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        print(f"📖 Opening Grimoire Script: {file_path}...\n")
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                for line_num, line in enumerate(f.readlines(), 1):
                    spell = line.strip()
                    if not spell or spell.startswith("#"):
                        continue
                    print(f"[{line_num}] -> {spell}")
                    tokens = tokenize(spell)
                    parser = Parser(tokens)
                    ast = parser.parse()
                    if ast:
                        evaluator.evaluate(ast)
            print("✨ Grimoire Script Execution Complete! ✨")
        except FileNotFoundError:
            print(f"🔮 [Spell Fizzled] Grimoire scroll not found: '{file_path}'")
        except Exception as e:
            print(f"🔮 [Spell Fizzled] Error on line {line_num}: {e}")
            
    else:
        print("✨ X# (X+ Preview) Live Grimoire Terminal Online ✨")
        print("Type 'help' for a list of spells, or 'exit' to close.\n")
        
        while True:
            try:
                spell = input("grimoire> ")
                if spell.strip().lower() in ["exit", "quit"]:
                    print("Closing grimoire. Until next time, mage! ✨")
                    break
                if not spell.strip() or spell.strip().startswith("#"):
                    continue
                    
                tokens = tokenize(spell)
                parser = Parser(tokens)
                ast = parser.parse()
                if ast:
                    evaluator.evaluate(ast)
                    
            except SyntaxError as e:
                print(f"{e}\n")
            except Exception as e:
                print(f"🔮 [Spell Fizzled] An unexpected error occurred: {e}\n")

                