import ast
import re
import json

class UnsupportedFeatureException(Exception):
    pass

class CGenerator(ast.NodeVisitor):
    def __init__(self):
        self.code = []
        self.indent_level = 0
        self.vars = {}
        self.array_sizes = {}
        self.structs = []
        self.hoisted_decls = []
        
    def indent(self):
        return "    " * self.indent_level
        
    def add(self, code_str):
        self.code.append(self.indent() + code_str)
        
    def visit_Module(self, node):
        classes = [n for n in node.body if isinstance(n, ast.ClassDef)]
        funcs = [n for n in node.body if isinstance(n, ast.FunctionDef)]
        stmts = [n for n in node.body if not isinstance(n, (ast.ClassDef, ast.FunctionDef))]
        
        for c in classes:
            self.visit(c)
            
        for f in funcs:
            self.visit(f)
            
        if stmts:
            self.add("int main() {")
            self.indent_level += 1
            old_vars = dict(self.vars)
            
            insert_idx = len(self.code)
            old_hoisted = list(self.hoisted_decls)
            self.hoisted_decls = []
            
            for s in stmts:
                self.visit(s)
            self.add("return 0;")
            self.indent_level -= 1
            self.code.append("}\n")
            
            for decl in reversed(self.hoisted_decls):
                self.code.insert(insert_idx, "    " * (self.indent_level + 1) + decl)
                
            self.hoisted_decls = old_hoisted
            self.vars = old_vars
            
        core_code = "\n".join(self.code)
        self.code = []
        
        preamble = "#include <stdio.h>\n"
        if any(x in core_code for x in ("malloc", "strtof", "atoi", "str_repeat", "str_concat", "__input", "__float_str")):
            preamble += "#include <stdlib.h>\n"
        if any(x in core_code for x in ("strlen", "strcpy", "strcmp", "str_repeat", "str_concat", "strcspn", "strdup")):
            preamble += "#include <string.h>\n"
        if "ex_buf__" in core_code or "setjmp" in core_code:
            preamble += "#include <setjmp.h>\n\njmp_buf ex_buf__;\n"
            
        preamble += "\n"
        
        if "str_repeat(" in core_code:
            preamble += "char* str_repeat(const char* str, int count) {\n    if (count <= 0) { char* r = malloc(1); r[0] = '\\0'; return r; }\n    int len = strlen(str);\n    char* result = malloc(len * count + 1);\n    result[0] = '\\0';\n    for (int i = 0; i < count; i++) { strcat(result, str); }\n    return result;\n}\n\n"
        if "str_concat(" in core_code:
            preamble += "char* str_concat(const char* str1, const char* str2) {\n    if (!str1) return strdup(str2 ? str2 : \"\");\n    if (!str2) return strdup(str1);\n    char* result = malloc(strlen(str1) + strlen(str2) + 1);\n    strcpy(result, str1);\n    strcat(result, str2);\n    return result;\n}\n\n"
        if "__input(" in core_code:
            preamble += "char* __input(const char* prompt) {\n    if (prompt) printf(\"%s\", prompt);\n    char* buf = malloc(256);\n    if (fgets(buf, 256, stdin)) {\n        buf[strcspn(buf, \"\\n\")] = 0;\n    }\n    return buf;\n}\n\n"
        if "__float_str(" in core_code:
            preamble += "float __float_str(const char* str) {\n    if (!str) return 0.0;\n    return strtof(str, NULL);\n}\n\n"

        self.code.append(preamble.strip() + "\n\n" + core_code)

    def visit_ClassDef(self, node):
        self.structs.append(node.name)
        attributes = set()
        for b in node.body:
            if isinstance(b, ast.FunctionDef) and b.name == '__init__':
                for stmt in b.body:
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == 'self':
                                attributes.add(target.attr)
        
        self.add(f"typedef struct {node.name} {{")
        self.indent_level += 1
        for attr in attributes:
            self.add(f"int {attr};")
        if not attributes:
            self.add("int _placeholder;")
        self.indent_level -= 1
        self.add(f"}} {node.name};\n")
        
        for b in node.body:
            if isinstance(b, ast.FunctionDef):
                args = [f"{node.name}* self"]
                for arg in b.args.args[1:]:
                    args.append(f"float {arg.arg}")
                
                self.add(f"float {node.name}_{b.name}({', '.join(args)}) {{")
                self.indent_level += 1
                for stmt in b.body:
                    if isinstance(stmt, ast.Return):
                        self.add(f"return {self.expr_to_c(stmt.value)};")
                    else:
                        self.visit(stmt)
                self.indent_level -= 1
                self.add("}\n")
            
    def visit_FunctionDef(self, node):
        args = ", ".join([f"float {arg.arg}" for arg in node.args.args])
        old_vars = dict(self.vars)
        for arg in node.args.args:
            self.vars[arg.arg] = "float"
            
        self.add(f"float {node.name}({args}) {{")
        self.indent_level += 1
        
        insert_idx = len(self.code)
        old_hoisted = list(self.hoisted_decls)
        self.hoisted_decls = []
        
        for stmt in node.body:
            self.visit(stmt)
        self.add("return 0;")
        self.indent_level -= 1
        self.add("}\n")
        
        for decl in reversed(self.hoisted_decls):
            self.code.insert(insert_idx, "    " * (self.indent_level + 1) + decl)
            
        self.hoisted_decls = old_hoisted
        self.vars = old_vars
        
    def get_type_and_c_val(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool): return "int", "1" if node.value else "0"
            elif isinstance(node.value, int): return "int", str(node.value)
            elif isinstance(node.value, float): return "float", str(node.value)
            elif isinstance(node.value, str): return "char*", json.dumps(node.value)
        elif isinstance(node, ast.Call):
            func_id = getattr(node.func, "id", "")
            if func_id == "float": return "float", self.expr_to_c(node)
            if func_id == "int": return "int", self.expr_to_c(node)
            if func_id == "input": return "char*", self.expr_to_c(node)
        elif isinstance(node, ast.BinOp):
            c_val = self.expr_to_c(node)
            if c_val.startswith("str_") or "concat" in c_val: return "char*", c_val
            return "float", c_val
        elif isinstance(node, ast.List):
            return "int[]", "{" + ", ".join(self.expr_to_c(elt) for elt in node.elts) + "}"
        return "float", self.expr_to_c(node)
        
    def expr_to_c(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool): return "1" if node.value else "0"
            if isinstance(node.value, str): return json.dumps(node.value)
            return str(node.value)
        elif isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self.expr_to_c(node.value)}->{node.attr}"
        elif isinstance(node, ast.BinOp):
            left_is_str = isinstance(node.left, ast.Constant) and isinstance(node.left.value, str) or (isinstance(node.left, ast.Name) and self.vars.get(node.left.id) in ("char[]", "char*"))
            right_is_str = isinstance(node.right, ast.Constant) and isinstance(node.right.value, str) or (isinstance(node.right, ast.Name) and self.vars.get(node.right.id) in ("char[]", "char*"))

            if left_is_str or right_is_str:
                if isinstance(node.op, ast.Mult):
                    str_part = self.expr_to_c(node.left) if left_is_str else self.expr_to_c(node.right)
                    int_part = self.expr_to_c(node.right) if left_is_str else self.expr_to_c(node.left)
                    return f"str_repeat({str_part}, {int_part})"
                elif isinstance(node.op, ast.Add):
                    return f"str_concat({self.expr_to_c(node.left)}, {self.expr_to_c(node.right)})"

            op_map = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Mod: "%", ast.FloorDiv: "/"}
            op = op_map.get(type(node.op), "?")
            return f"({self.expr_to_c(node.left)} {op} {self.expr_to_c(node.right)})"
        elif isinstance(node, ast.UnaryOp):
            op_map = {ast.UAdd: "+", ast.USub: "-", ast.Not: "!", ast.Invert: "~"}
            op = op_map.get(type(node.op), "")
            return f"({op}{self.expr_to_c(node.operand)})"
        elif isinstance(node, ast.BoolOp):
            op_c = " && " if isinstance(node.op, ast.And) else " || "
            return "(" + op_c.join(self.expr_to_c(v) for v in node.values) + ")"
        elif getattr(ast, 'IfExp', None) and isinstance(node, ast.IfExp):
            return f"({self.expr_to_c(node.test)} ? {self.expr_to_c(node.body)} : {self.expr_to_c(node.orelse)})"
        elif isinstance(node, ast.Compare):
            op = type(node.ops[0])
            if op == ast.In:
                left = self.expr_to_c(node.left)
                right = node.comparators[0]
                if isinstance(right, (ast.Tuple, ast.List)):
                    conds = []
                    for t_val in right.elts:
                        c_val = self.expr_to_c(t_val)
                        if '"' in c_val:
                            conds.append(f"(strcmp({left}, {c_val}) == 0)")
                        else:
                            conds.append(f"({left} == {c_val})")
                    return "(" + " || ".join(conds) + ")"
                return "0"
            else:
                op_map = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
                op_str = op_map.get(op, "==")
                left = self.expr_to_c(node.left)
                right = self.expr_to_c(node.comparators[0])
                if '"' in right or '"' in left or "input" in right or "input" in left:
                    if op == ast.Eq: return f"(strcmp({left}, {right}) == 0)"
                    if op == ast.NotEq: return f"(strcmp({left}, {right}) != 0)"
                return f"({left} {op_str} {right})"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                obj = self.expr_to_c(node.func.value)
                var_type = self.vars.get(node.func.value.id, "") if isinstance(node.func.value, ast.Name) else ""
                struct_name = var_type.replace("*", "") if "*" in var_type else "Unknown"
                args = [obj] + [self.expr_to_c(arg) for arg in node.args]
                return f"{struct_name}_{node.func.attr}({', '.join(args)})"
            elif isinstance(node.func, ast.Name):
                func_id = node.func.id
                if func_id == "input":
                    msg = self.expr_to_c(node.args[0]) if node.args else '""'
                    return f"__input({msg})"
                if func_id == "float":
                    arg = self.expr_to_c(node.args[0]) if node.args else '0'
                    if "input" in arg or '"' in arg:
                        return f"__float_str({arg})"
                    return f"((float)({arg}))"
                if func_id == "int":
                    arg = self.expr_to_c(node.args[0]) if node.args else '0'
                    if "input" in arg or '"' in arg:
                        return f"atoi({arg})"
                    return f"((int)({arg}))"
                if func_id == "len":
                    arg = self.expr_to_c(node.args[0]) if node.args else '""'
                    if "input" in arg or '"' in arg or "concat" in arg or "str_" in arg:
                        return f"strlen({arg})"
                    return f"(sizeof({arg}) / sizeof({arg}[0]))"
                args = ", ".join(self.expr_to_c(arg) for arg in node.args)
                return f"{node.func.id}({args})"
        elif isinstance(node, (ast.Subscript, ast.Tuple, ast.Set)):
            if isinstance(node, ast.Subscript):
                return f"{self.expr_to_c(node.value)}[{self.expr_to_c(node.slice)}]"
            elif isinstance(node, ast.Tuple):
                return "{" + ", ".join(self.expr_to_c(v) for v in node.elts) + "}"
        return "0"

    def visit_Assign(self, node):
        target = node.targets[0]
        if isinstance(target, ast.Attribute):
            self.add(f"{self.expr_to_c(target)} = {self.expr_to_c(node.value)};")
            return
            
        if isinstance(target, ast.Name):
            var_name = target.id
            if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id in self.structs:
                struct_name = node.value.func.id
                self.vars[var_name] = struct_name + "*"
                self.hoisted_decls.append(f"{struct_name}* {var_name} = NULL;")
                self.add(f"{var_name} = malloc(sizeof({struct_name}));")
                args = [var_name] + [self.expr_to_c(arg) for arg in node.value.args]
                self.add(f"{struct_name}___init__({', '.join(args)});")
                return

            if isinstance(node.value, ast.ListComp):
                comp = node.value.generators[0]
                iter_obj = comp.iter.id
                iter_target = comp.target.id
                size = self.array_sizes.get(iter_obj, 100)
                self.array_sizes[var_name] = size
                self.vars[var_name] = "int[]"
                # Arrays don't hoist easily without pointers, kept inline.
                self.add(f"int {var_name}[{size}];")
                self.add(f"for (int _i = 0; _i < {size}; _i++) {{")
                self.indent_level += 1
                self.add(f"int {iter_target} = {iter_obj}[_i];")
                self.add(f"{var_name}[_i] = {self.expr_to_c(node.value.elt)};")
                self.indent_level -= 1
                self.add("}")
                return

            t_type, val = self.get_type_and_c_val(node.value)
            if var_name not in self.vars:
                self.vars[var_name] = t_type
                if t_type == "char[]":
                    self.add(f"char {var_name}[] = {val};")
                elif t_type == "int[]":
                    size = len(node.value.elts) if isinstance(node.value, ast.List) else 100
                    self.array_sizes[var_name] = size
                    self.add(f"int {var_name}[{size}] = {val};")
                elif "char*" in t_type:
                    self.hoisted_decls.append(f"char* {var_name} = NULL;")
                    self.add(f"{var_name} = {val};")
                else:
                    self.hoisted_decls.append(f"{t_type} {var_name} = 0;")
                    self.add(f"{var_name} = {val};")
            else:
                prev_type = self.vars[var_name]
                if prev_type == "char[]" or prev_type == "char*":
                    self.add(f"strcpy({var_name}, {val});")
                else:
                    self.add(f"{var_name} = {val};")
                    
    def visit_AugAssign(self, node):
        target = node.target
        if isinstance(target, ast.Name):
            op_map = {ast.Add: "+=", ast.Sub: "-=", ast.Mult: "*=", ast.Div: "/="}
            op = op_map.get(type(node.op), "=")
            val = self.expr_to_c(node.value)
            self.add(f"{target.id} {op} {val};")

    def visit_If(self, node):
        cond = self.expr_to_c(node.test)
        self.add(f"if ({cond}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        
        if node.orelse:
            self.add("} else {")
            self.indent_level += 1
            for stmt in node.orelse:
                self.visit(stmt)
            self.indent_level -= 1
            self.add("}")
        else:
            self.add("}")

    def visit_While(self, node):
        cond = self.expr_to_c(node.test)
        if hasattr(node.test, 'value') and isinstance(node.test.value, bool) and getattr(node.test, 'value') == True:
             cond = "1"
        self.add(f"while ({cond}) {{")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self.add("}")
        
    def visit_Break(self, node):
        self.add("break;")
        
    def visit_Continue(self, node):
        self.add("continue;")
        
    def visit_For(self, node):
        if isinstance(node.iter, ast.Call) and getattr(node.iter.func, 'id', '') == "range":
            args = node.iter.args
            target = node.target.id
            if len(args) == 1:
                start, end = "0", self.expr_to_c(args[0])
            elif len(args) == 2:
                start, end = self.expr_to_c(args[0]), self.expr_to_c(args[1])
            else:
                start, end = "0", "0"
            self.vars[target] = "int"
            self.add(f"for (int {target} = {start}; {target} < {end}; {target}++) {{")
            self.indent_level += 1
            for stmt in node.body:
                self.visit(stmt)
            self.indent_level -= 1
            self.add("}")
        elif isinstance(node.iter, ast.Name):
            iter_obj = node.iter.id
            target = node.target.id
            size = self.array_sizes.get(iter_obj, 100)
            self.vars[target] = "int"
            self.add(f"for (int _c = 0; _c < {size}; _c++) {{")
            self.indent_level += 1
            self.add(f"int {target} = {iter_obj}[_c];")
            for stmt in node.body:
                self.visit(stmt)
            self.indent_level -= 1
            self.add("}")

    def visit_With(self, node):
        for item in node.items:
            if isinstance(item.context_expr, ast.Call) and getattr(item.context_expr.func, 'id', '') == 'open':
                args = item.context_expr.args
                fname = self.expr_to_c(args[0])
                mode = self.expr_to_c(args[1]) if len(args) > 1 else '"r"'
                fvar = item.optional_vars.id if item.optional_vars else "file_ptr"
                
                self.add(f"FILE *{fvar} = fopen({fname}, {mode});")
                self.add(f"if ({fvar}) {{")
                self.indent_level += 1
                for stmt in node.body:
                    self.visit(stmt)
                self.add(f"fclose({fvar});")
                self.indent_level -= 1
                self.add("}")
                
    def visit_Try(self, node):
        self.add("if (!setjmp(ex_buf__)) { // Try block")
        self.indent_level += 1
        for stmt in node.body:
            self.visit(stmt)
        self.indent_level -= 1
        self.add("} else { // Except block")
        self.indent_level += 1
        for handler in node.handlers:
            for stmt in handler.body:
                self.visit(stmt)
        self.indent_level -= 1
        self.add("}")

    def visit_Raise(self, node):
        self.add("longjmp(ex_buf__, 1); // Raise Exception")

    def visit_Import(self, node):
        pass

    def visit_ImportFrom(self, node):
        pass

    def visit_Return(self, node):
        val = self.expr_to_c(node.value) if node.value else "0"
        self.add(f"return {val};")
        
    def visit_Expr(self, node):
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            lines = node.value.value.split('\n')
            if len(lines) == 1:
                self.add(f"// {lines[0]}")
            else:
                self.add("/*")
                for line in lines:
                    self.add(f" * {line}")
                self.add(" */")
        elif isinstance(node.value, ast.Call) and getattr(node.value.func, "id", "") == "print":
            args_c = []
            fmt_str = []
            for a in node.value.args:
                if getattr(ast, 'JoinedStr', None) and isinstance(a, ast.JoinedStr):
                    inner_fmt = []
                    for v in a.values:
                        if isinstance(v, ast.Constant):
                            inner_fmt.append(str(v.value).replace("%", "%%").replace("\n", "\\n"))
                        elif getattr(ast, 'FormattedValue', None) and isinstance(v, ast.FormattedValue):
                            c_expr = self.expr_to_c(v.value)
                            if isinstance(v.value, ast.Name):
                                vtype = self.vars.get(v.value.id, "int")
                                if vtype in ("char[]", "char*"): inner_fmt.append("%s")
                                elif vtype == "float": inner_fmt.append("%.2f")
                                else: inner_fmt.append("%d")
                                args_c.append(v.value.id)
                            else:
                                if c_expr.startswith("str_") or "concat" in c_expr: inner_fmt.append("%s")
                                elif "float" in c_expr or "." in c_expr: inner_fmt.append("%.2f")
                                else: inner_fmt.append("%f")
                                args_c.append(c_expr)
                    fmt_str.append("".join(inner_fmt))
                elif isinstance(a, ast.Constant):
                    if isinstance(a.value, str):
                        fmt_str.append("%s")
                        args_c.append(json.dumps(a.value))
                    elif isinstance(a.value, float):
                        fmt_str.append("%.2f")
                        args_c.append(str(a.value))
                    else:
                        fmt_str.append("%d")
                        args_c.append(str(a.value))
                elif isinstance(a, ast.Name):
                    vtype = self.vars.get(a.id, "int")
                    if vtype in ("char[]", "char*"):
                        fmt_str.append("%s")
                    elif vtype == "float":
                        fmt_str.append("%.2f")
                    else:
                        fmt_str.append("%d")
                    args_c.append(a.id)
                else:
                    try:
                        c_expr = self.expr_to_c(a)
                        if c_expr.startswith("str_") or "concat" in c_expr:
                            fmt_str.append("%s")
                        elif "float" in c_expr:
                            fmt_str.append("%.2f")
                        else:
                            fmt_str.append("%f")
                        args_c.append(c_expr)
                    except:
                        fmt_str.append("%d")
                        args_c.append("0")
            
            fmt = " ".join(fmt_str) + "\\n"
            if args_c:
                self.add(f'printf("{fmt}", {", ".join(args_c)});')
            else:
                self.add('printf("\\n");')
        else:
            self.add(f"{self.expr_to_c(node.value)};")

    def visit_Pass(self, node):
        self.add("// pass")

    def generic_visit(self, node):
        unsupported = (ast.Dict, ast.Set, ast.DictComp, ast.SetComp, getattr(ast, 'GeneratorExp', None),
                       ast.Lambda, ast.Yield, ast.YieldFrom, ast.Await)
        if hasattr(ast, 'Match') and isinstance(node, ast.Match):
            self.add("/* Unsupported Block: Pattern Matching (Ignored by EcoCode) */")
            return
        if any(isinstance(node, t) for t in unsupported if t is not None):
            self.add(f"/* Unsupported Heavily-Dynamic Block: {node.__class__.__name__} (Ignored by EcoCode) */")
            return
            
        try:
            super().generic_visit(node)
        except Exception:
            self.add(f"/* Unknown Fallback Bypassed: {node.__class__.__name__} */")


def convert_code(python_code):
    try:
        # Directly parse without regex interpolation to avoid breaking block indent syntax
        tree = ast.parse(python_code)
        
        visitor = CGenerator()
        visitor.visit(tree)
        c_code = "\n".join(visitor.code)
        
        return {"success": True, "c_code": c_code}
    except SyntaxError:
        return {"success": False, "error": "[EcoCode Warning] Invalid Python Syntax detected by parser."}
    except Exception as e:
        return {"success": False, "error": f"[EcoCode System Alert] Core execution failed safely: {str(e)}. The code architecture relies heavily on nested dynamic variables impossible to map to memory-efficient static C limits."}
