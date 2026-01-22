"""
Step 4: Compare Regulatory Rules against Bank Policy and System Rules
Fully generalized, scalable comparison - works with ANY input.
Uses semantic matching for parameter comparison.
"""

import json
import csv
import re
from pathlib import Path
from typing import Optional
from difflib import SequenceMatcher
from concurrent.futures import ThreadPoolExecutor
from langchain_ollama import OllamaLLM

# =====================================================
# CONFIG
# =====================================================
MODEL_NAME = "qwen2.5:3b-instruct"
USE_LLM_FOR_MATCHING = True  # Set to False for pure string matching (faster but less accurate)
USE_SEMANTIC_COMPARISON = False  # Set to True to enable slow LLM-based semantic comparison (more accurate but very slow)


# =====================================================
# GENERALIZED PARAMETER MATCHING
# =====================================================
def normalize_text(text: str) -> str:
    """Normalize text for comparison - lowercase, remove special chars."""
    if not text:
        return ""
    return re.sub(r'[^a-z0-9]', '', text.lower())


def get_words(param: str) -> set:
    """Extract meaningful words from a parameter name."""
    if not param:
        return set()
    # Split on underscores, camelCase, numbers
    words = re.split(r'[_\s]+', param.lower())
    # Also split camelCase
    expanded = []
    for word in words:
        expanded.extend(re.findall(r'[a-z]+', word))
    # Filter out very short words and common suffixes
    meaningful = {w for w in expanded if len(w) > 2 and w not in {'max', 'min', 'count', 'ratio', 'value'}}
    return meaningful


def string_similarity(s1: str, s2: str) -> float:
    """Calculate string similarity using multiple methods."""
    if not s1 or not s2:
        return 0.0
    
    n1 = normalize_text(s1)
    n2 = normalize_text(s2)
    
    if not n1 or not n2:
        return 0.0
    
    # Exact match
    if n1 == n2:
        return 1.0
    
    # One contains the other
    if n1 in n2 or n2 in n1:
        return 0.85
    
    # Word overlap (most important for parameter matching)
    words1 = get_words(s1)
    words2 = get_words(s2)
    
    if words1 and words2:
        overlap = words1 & words2
        if overlap:
            jaccard = len(overlap) / len(words1 | words2)
            return max(0.7, jaccard)  # At least 0.7 if any word matches
    
    # Sequence matching as fallback
    return SequenceMatcher(None, n1, n2).ratio()


def parameters_match(param1: str, param2: str, threshold: float = 0.4) -> bool:
    """
    Determine if two parameter names refer to the same concept.
    Uses word-based matching - no hardcoded mappings.
    """
    similarity = string_similarity(param1, param2)
    return similarity >= threshold


def operators_compatible(op1: str, op2: str) -> bool:
    """Check if two operators are of the same type (both max or both min)."""
    if not op1 or not op2:
        return True
    
    op1 = op1.upper()
    op2 = op2.upper()
    
    max_ops = {"LTE", "LT", "<=", "<"}
    min_ops = {"GTE", "GT", ">=", ">"}
    eq_ops = {"EQUALS", "EQ", "=", "=="}
    
    if op1 in max_ops and op2 in max_ops:
        return True
    if op1 in min_ops and op2 in min_ops:
        return True
    if op1 in eq_ops and op2 in eq_ops:
        return True
    
    return False


def normalize_operator(op: str) -> str:
    """Normalize operator to standard form."""
    if not op:
        return ""
    
    op_map = {
        "lte": "<=", "gte": ">=", "lt": "<", "gt": ">",
        "equals": "==", "eq": "==",
        "<=": "<=", ">=": ">=", "<": "<", ">": ">",
        "=": "==", "==": "==",
    }
    return op_map.get(op.lower().strip(), op)


# =====================================================
# THRESHOLD COMPARISON (GENERALIZED)
# =====================================================
def compare_thresholds(
    reg_threshold: dict,
    cmp_threshold: dict
) -> tuple[bool, str]:
    """
    Compare two thresholds. Determines if cmp_threshold is at least as strict.
    Fully generalized - no hardcoded parameter knowledge.
    """
    reg_op = normalize_operator(reg_threshold.get("operator", ""))
    cmp_op = normalize_operator(cmp_threshold.get("operator", ""))
    
    reg_val = reg_threshold.get("value_numeric")
    cmp_val = cmp_threshold.get("value_numeric")
    
    reg_param = reg_threshold.get("parameter", "unknown")
    cmp_param = cmp_threshold.get("parameter", "unknown")
    
    # Handle boolean values
    if isinstance(reg_val, bool) or isinstance(cmp_val, bool):
        if reg_val == cmp_val:
            return True, f"Match: both {reg_val}"
        return False, f"Mismatch: reg={reg_val}, found={cmp_val}"
    
    # Handle None/missing values
    if reg_val is None or cmp_val is None:
        return True, "Cannot compare (missing value)"
    
    # Convert to float
    try:
        reg_val = float(reg_val)
        cmp_val = float(cmp_val)
    except (TypeError, ValueError):
        return True, "Cannot compare (non-numeric)"
    
    # Comparison based on operator type
    if reg_op in ["<=", "<"]:
        # MAX limit - stricter means LOWER value
        if cmp_op in ["<=", "<"]:
            if cmp_val <= reg_val:
                return True, f"OK: {cmp_val} ≤ {reg_val}"
            else:
                return False, f"FAIL: allows {cmp_val}, reg caps at {reg_val}"
    
    elif reg_op in [">=", ">"]:
        # MIN requirement - stricter means HIGHER value
        if cmp_op in [">=", ">"]:
            if cmp_val >= reg_val:
                return True, f"OK: {cmp_val} ≥ {reg_val}"
            else:
                return False, f"FAIL: requires {cmp_val}, reg min is {reg_val}"
    
    elif reg_op == "==":
        if cmp_val == reg_val:
            return True, f"OK: exact match {cmp_val}"
        return False, f"FAIL: {cmp_val} ≠ {reg_val}"
    
    return True, "Review needed (operator mismatch)"


# =====================================================
# LLM-BASED SEMANTIC MATCHING (OPTIONAL, FAST)
# =====================================================
llm = None

def get_llm():
    global llm
    if llm is None:
        llm = OllamaLLM(model=MODEL_NAME, temperature=0)
    return llm


def llm_parameters_match(param1: str, param2: str) -> tuple[bool, float, str]:
    """
    Use LLM to determine if two parameters are semantically related.
    Returns (is_match, confidence, explanation).
    Strict matching - only returns True if absolutely certain.
    """
    prompt = f"""Are these two parameter names referring to EXACTLY the same financial metric or requirement?

Parameter 1: {param1}
Parameter 2: {param2}

Rules:
- Only say "yes" if they are EXACTLY the same concept
- Say "no" if they are different, related but not identical, or if unsure

Respond in this exact format:
ANSWER: yes or no
REASON: one brief sentence explaining why"""
    
    try:
        response = get_llm().invoke(prompt).strip()
        lines = response.split('\n')
        
        answer = "no"
        reason = "Could not determine"
        
        for line in lines:
            if line.upper().startswith("ANSWER:"):
                answer = line.split(":", 1)[1].strip().lower()
            elif line.upper().startswith("REASON:"):
                reason = line.split(":", 1)[1].strip()
        
        is_match = answer.startswith("yes")
        return is_match, 0.9 if is_match else 0.1, reason
    except Exception as e:
        return False, 0.0, f"LLM error: {str(e)}"


# =====================================================
# FIND BEST MATCHING THRESHOLD
# =====================================================
def find_best_match(
    reg_threshold: dict,
    candidate_thresholds: list[dict],
    use_llm: bool = USE_LLM_FOR_MATCHING
) -> Optional[tuple[dict, float]]:
    """
    Find the best matching threshold from candidates.
    Returns (best_match, confidence) or None.
    """
    reg_param = reg_threshold.get("parameter", "")
    reg_op = reg_threshold.get("operator", "")
    
    if not reg_param:
        return None
    
    best_match = None
    best_score = 0.0
    
    for cmp_t in candidate_thresholds:
        cmp_param = cmp_t.get("parameter", "")
        cmp_op = cmp_t.get("operator", "")
        
        if not cmp_param:
            continue
        
        # String similarity score
        str_score = string_similarity(reg_param, cmp_param)
        
        # Operator compatibility bonus
        op_bonus = 0.1 if operators_compatible(reg_op, cmp_op) else 0
        
        total_score = str_score + op_bonus
        
        # If high string similarity, use it directly
        if str_score >= 0.7:
            if total_score > best_score:
                best_match = cmp_t
                best_score = total_score
        
        # If moderate similarity and LLM enabled, verify with LLM
        elif str_score >= 0.3 and use_llm:
            is_match, llm_conf, llm_reason = llm_parameters_match(reg_param, cmp_param)
            if is_match:
                adjusted_score = (str_score + llm_conf) / 2 + op_bonus
                if adjusted_score > best_score:
                    best_match = cmp_t
                    best_match["_llm_reason"] = llm_reason
                    best_score = adjusted_score
    
    if best_match and best_score >= 0.4:
        return best_match, best_score
    
    return None


# =====================================================
# SEMANTIC SCOPE COMPARISON (NEW)
# =====================================================
def compare_applies_to(reg_applies_to: str, policy_applies_to: str) -> tuple[float, str]:
    """
    Compare who/what the rules apply to.
    Returns (match_score 0.0-1.0, explanation)
    """
    if not reg_applies_to or not policy_applies_to:
        return 1.0, "No scope to compare"
    
    reg_lower = reg_applies_to.lower()
    policy_lower = policy_applies_to.lower()
    
    # Exact match
    if reg_lower == policy_lower:
        return 1.0, f"Exact scope match: '{policy_applies_to}'"
    
    # Check for containment
    if reg_lower in policy_lower or policy_lower in reg_lower:
        return 0.8, f"Partial scope match: reg='{reg_applies_to}' vs policy='{policy_applies_to}'"
    
    # Word overlap analysis
    reg_words = set(re.findall(r'\b\w+\b', reg_lower))
    policy_words = set(re.findall(r'\b\w+\b', policy_lower))
    
    # Remove common stop words
    stop_words = {'the', 'a', 'an', 'and', 'or', 'in', 'on', 'for', 'to', 'of', 'with', 'any', 'all'}
    reg_words = reg_words - stop_words
    policy_words = policy_words - stop_words
    
    if reg_words and policy_words:
        overlap = reg_words & policy_words
        if overlap:
            jaccard = len(overlap) / len(reg_words | policy_words)
            if jaccard >= 0.5:
                return jaccard, f"Scope overlap ({len(overlap)} common terms): {overlap}"
    
    return 0.3, f"Scope mismatch: reg='{reg_applies_to}' vs policy='{policy_applies_to}'"


def semantic_rule_compare(reg_rule: dict, policy_rule: dict) -> tuple[str, float, str]:
    """
    Use LLM to do full semantic comparison of two rules.
    Returns (status: COMPLIANT/PARTIAL/NON_COMPLIANT, confidence, explanation)
    """
    reg_desc = reg_rule.get("description", "")
    reg_applies = reg_rule.get("applies_to", "")
    reg_conditions = reg_rule.get("conditions", "")
    
    policy_desc = policy_rule.get("description", "")
    policy_applies = policy_rule.get("applies_to", "")
    policy_conditions = policy_rule.get("conditions", "")
    
    prompt = f"""Compare these two rules for regulatory compliance. Determine if the BANK POLICY meets or exceeds the REGULATORY requirement.

REGULATORY RULE:
- Description: {reg_desc}
- Applies to: {reg_applies}
- Conditions: {reg_conditions}

BANK POLICY:
- Description: {policy_desc}
- Applies to: {policy_applies}
- Conditions: {policy_conditions}

ANALYSIS CRITERIA:
1. SCOPE: Does the policy cover ALL cases the regulation covers? 
   - Example: If reg says "agricultural industry customers" and policy says "farmers", that's PARTIAL (farmers ⊂ agricultural industry)
   - Example: If reg says "after 2003" and policy says "after 2005", that's NON_COMPLIANT (excludes 2003-2005 customers)

2. VALUES: Are policy thresholds at least as favorable?
   - Example: If reg requires "5% discount" and policy gives "7% discount", that's COMPLIANT (exceeds requirement)
   - Example: If reg requires "5% discount" and policy gives "3% discount", that's NON_COMPLIANT

3. CONDITIONS: Are policy conditions more relaxed or equally strict?

Respond in this EXACT format (one line each):
STATUS: COMPLIANT | PARTIAL | NON_COMPLIANT
CONFIDENCE: 0.0 to 1.0
SCOPE_ISSUE: YES | NO
VALUE_ISSUE: YES | NO  
EXPLANATION: Brief explanation of the comparison result"""

    try:
        response = get_llm().invoke(prompt).strip()
        lines = response.split('\n')
        
        status = "NON_COMPLIANT"
        confidence = 0.5
        explanation = "Could not parse LLM response"
        
        for line in lines:
            line = line.strip()
            if line.upper().startswith("STATUS:"):
                status_val = line.split(":", 1)[1].strip().upper()
                if "COMPLIANT" in status_val and "NON" not in status_val:
                    status = "COMPLIANT"
                elif "PARTIAL" in status_val:
                    status = "PARTIAL"
                else:
                    status = "NON_COMPLIANT"
            elif line.upper().startswith("CONFIDENCE:"):
                try:
                    confidence = float(line.split(":", 1)[1].strip())
                except:
                    confidence = 0.5
            elif line.upper().startswith("EXPLANATION:"):
                explanation = line.split(":", 1)[1].strip()
        
        return status, confidence, explanation
    except Exception as e:
        return "NON_COMPLIANT", 0.0, f"LLM error: {str(e)}"


# =====================================================
# RULE COMPARISON (ENHANCED)
# =====================================================
def compare_rule(
    reg_rule: dict,
    source_rules: list[dict],
    source_type: str
) -> tuple[str, str]:
    """
    Compare a regulatory rule against source rules.
    Uses multi-layer comparison:
    1. Threshold matching (fast, precise for numeric)
    2. Scope comparison (applies_to field)
    3. Semantic LLM comparison (for full context)
    """
    reg_thresholds = reg_rule.get("thresholds", [])
    reg_applies_to = reg_rule.get("applies_to", "")
    reg_description = reg_rule.get("description", "")
    
    # If no thresholds, try semantic comparison (only if enabled)
    if not reg_thresholds:
        if USE_SEMANTIC_COMPARISON:
            # Find best matching policy by description similarity
            best_match = None
            best_score = 0.0
            
            for policy in source_rules:
                policy_desc = policy.get("description", "")
                sim = string_similarity(reg_description, policy_desc)
                if sim > best_score:
                    best_score = sim
                    best_match = policy
            
            if best_match and best_score > 0.3:
                # Do semantic comparison
                status, confidence, explanation = semantic_rule_compare(reg_rule, best_match)
                policy_id = best_match.get("rule_id", best_match.get("clause_id", "?"))
                
                if status == "COMPLIANT":
                    return "Yes", f"[{policy_id}] Semantic match: {explanation} (confidence: {confidence:.2f})"
                elif status == "PARTIAL":
                    return "Partial", f"[{policy_id}] Partial match: {explanation} (confidence: {confidence:.2f})"
                else:
                    return "No", f"[{policy_id}] Semantic mismatch: {explanation}"
        
        return "N/A", "No thresholds to compare"
    
    # Collect all thresholds from source rules
    all_source_thresholds = []
    source_rules_by_id = {}
    for rule in source_rules:
        rule_id = rule.get("rule_id", rule.get("clause_id", ""))
        source_rules_by_id[rule_id] = rule
        for t in rule.get("thresholds", []):
            t_copy = t.copy()
            t_copy["_source_id"] = rule_id
            t_copy["_source_applies_to"] = rule.get("applies_to", "")
            all_source_thresholds.append(t_copy)
    
    if not all_source_thresholds:
        # No thresholds in source rules - try semantic comparison only if enabled
        if USE_SEMANTIC_COMPARISON:
            best_match = None
            best_score = 0.0
            
            for policy in source_rules:
                policy_desc = policy.get("description", "")
                sim = string_similarity(reg_description, policy_desc)
                if sim > best_score:
                    best_score = sim
                    best_match = policy
            
            if best_match and best_score > 0.2:
                status, confidence, explanation = semantic_rule_compare(reg_rule, best_match)
                policy_id = best_match.get("rule_id", best_match.get("clause_id", "?"))
                
                if status == "COMPLIANT":
                    return "Yes", f"[{policy_id}] Semantic match: {explanation} (confidence: {confidence:.2f})"
                elif status == "PARTIAL":
                    return "Partial", f"[{policy_id}] Partial match: {explanation} (confidence: {confidence:.2f})"
                else:
                    return "No", f"[{policy_id}] Semantic mismatch: {explanation}"
        
        return "No", f"No {source_type} rules with thresholds"
    
    # Compare each regulatory threshold
    all_compliant = True
    scope_issues = []
    threshold_explanations = []
    matched_policy_ids = set()
    
    for reg_t in reg_thresholds:
        param = reg_t.get("parameter", "unknown")
        
        # Find best matching threshold
        match_result = find_best_match(reg_t, all_source_thresholds)
        
        if match_result is None:
            # STRICT: No match = Non-compliant
            all_compliant = False
            threshold_explanations.append(f"{param}: ✗ NO MATCHING RULE FOUND")
            continue
        
        matched_t, confidence = match_result
        source_id = matched_t.get("_source_id", "?")
        matched_policy_ids.add(source_id)
        
        # Compare the thresholds
        is_compliant, explanation = compare_thresholds(reg_t, matched_t)
        
        if is_compliant:
            threshold_explanations.append(f"{param} [{source_id}]: ✓ {explanation}")
        else:
            all_compliant = False
            threshold_explanations.append(f"{param} [{source_id}]: ✗ {explanation}")
        
        # Also compare scope (applies_to)
        policy_applies_to = matched_t.get("_source_applies_to", "")
        if reg_applies_to and policy_applies_to:
            scope_score, scope_exp = compare_applies_to(reg_applies_to, policy_applies_to)
            if scope_score < 0.7:
                scope_issues.append(f"[{source_id}] {scope_exp}")
    
    # Build final explanation
    explanation_parts = threshold_explanations
    
    if scope_issues:
        explanation_parts.append(f"⚠️ SCOPE CONCERNS: {'; '.join(scope_issues)}")
        # Don't fail on scope issues alone, but flag it
        if all_compliant:
            return "Partial", "; ".join(explanation_parts)
    
    status = "Yes" if all_compliant else "No"
    return status, "; ".join(explanation_parts)


# =====================================================
# MAIN
# =====================================================
def load_json(path: Path) -> list[dict]:
    if not path.exists():
        print(f"⚠️ Not found: {path}")
        return []
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    project_root = Path(__file__).parent.parent
    input_dir = project_root / "data" / "final_jsons"
    output_dir = project_root / "data" / "final_jsons"
    
    print("=" * 60)
    print("COMPLIANCE COMPARISON ENGINE (GENERALIZED)")
    print("=" * 60)
    
    # Load rules
    print("\n📂 Loading rules...")
    reg_rules = load_json(input_dir / "regulatory_rules.json")
    policy_rules = load_json(input_dir / "bank_policy_rules.json")
    system_rules = load_json(input_dir / "system_rules.json")
    
    print(f"   Regulatory: {len(reg_rules)}")
    print(f"   Policy: {len(policy_rules)}")
    print(f"   System: {len(system_rules)}")
    
    # Compare
    csv_rows = []
    print("\n🔍 Comparing...")
    
    for reg in reg_rules:
        reg_id = reg.get("clause_id", reg.get("rule_id", "?"))
        reg_name = reg.get("regulation_name", reg.get("description", "")[:40])
        
        clause_display = f"{reg_name} ({reg_id})"
        
        policy_status, policy_exp = compare_rule(reg, policy_rules, "policy")
        system_status, system_exp = compare_rule(reg, system_rules, "system")
        
        combined_exp = f"Policy: {policy_exp} | System: {system_exp}"
        
        csv_rows.append({
            "Regulatory Clause": clause_display,
            "Compliant with Bank Policy": policy_status,
            "Compliant with System Rules": system_status,
            "Explanation": combined_exp
        })
        
        p_icon = "✓" if policy_status == "Yes" else ("⚠" if policy_status in ["N/A", "Partial"] else "✗")
        s_icon = "✓" if system_status == "Yes" else ("⚠" if system_status in ["N/A", "Partial"] else "✗")
        print(f"   [{reg_id}] Policy: {p_icon} | System: {s_icon}")
    
    # Save CSV
    output_csv = output_dir / "compliance_report.csv"
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "Regulatory Clause",
            "Compliant with Bank Policy", 
            "Compliant with System Rules",
            "Explanation"
        ])
        writer.writeheader()
        writer.writerows(csv_rows)
    
    print(f"\n✅ Saved: {output_csv}")
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    p_ok = sum(1 for r in csv_rows if r["Compliant with Bank Policy"] == "Yes")
    p_partial = sum(1 for r in csv_rows if r["Compliant with Bank Policy"] == "Partial")
    s_ok = sum(1 for r in csv_rows if r["Compliant with System Rules"] == "Yes")
    s_partial = sum(1 for r in csv_rows if r["Compliant with System Rules"] == "Partial")
    total = len(csv_rows)
    
    print(f"\n   Policy: {p_ok}/{total} compliant, {p_partial} partial")
    print(f"   System: {s_ok}/{total} compliant, {s_partial} partial")
    
    # Non-compliant
    p_fail = [r for r in csv_rows if r["Compliant with Bank Policy"] == "No"]
    s_fail = [r for r in csv_rows if r["Compliant with System Rules"] == "No"]
    p_partial_list = [r for r in csv_rows if r["Compliant with Bank Policy"] == "Partial"]
    s_partial_list = [r for r in csv_rows if r["Compliant with System Rules"] == "Partial"]
    
    if p_fail:
        print(f"\n❌ Policy non-compliant:")
        for r in p_fail:
            print(f"   - {r['Regulatory Clause']}")
    
    if p_partial_list:
        print(f"\n⚠️ Policy partial compliance (scope concerns):")
        for r in p_partial_list:
            print(f"   - {r['Regulatory Clause']}")
    
    if s_fail:
        print(f"\n❌ System non-compliant:")
        for r in s_fail:
            print(f"   - {r['Regulatory Clause']}")
    
    if s_partial_list:
        print(f"\n⚠️ System partial compliance (scope concerns):")
        for r in s_partial_list:
            print(f"   - {r['Regulatory Clause']}")


if __name__ == "__main__":
    main()
