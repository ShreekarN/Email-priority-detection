# Evaluate email priority using deterministic logic
def apply_rules(email_text):
    # Convert email to lower case for matching
    text = email_text.lower()
    
    # Define keywords suggesting high urgency levels
    urgent_keywords = ['urgent', 'immediate', 'action required', 'critical', 'deadline']
    # Define keywords suggesting medium urgency levels
    medium_keywords = ['meeting', 'update', 'scheduled', 'review', 'follow up']
    
    # Check for presence of urgent keywords
    if any(word in text for word in urgent_keywords):
        return 2, "Rule: Urgent keywords detected in text"
        
    # Check for presence of medium keywords
    if any(word in text for word in medium_keywords):
        return 1, "Rule: Medium importance keywords detected"
        
    # Return low priority if no rules match
    return 0, "Rule: No specific triggers were found"

# Adjust predicted priority based on rules
def hybrid_decision_logic(ml_priority, rule_priority, explanation):
    # Rule priority takes precedence over machine learning
    if rule_priority > ml_priority:
        return rule_priority, f"Hybrid: Escalated by rules ({explanation})"
    # Use machine learning prediction by default
    return ml_priority, "Final Decision: Machine learning semantic prediction"
