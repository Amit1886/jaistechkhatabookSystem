with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Let's inspect the 2 unclosed </div> tags before p_end
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
print(repr(text[p_end-100:p_end]))
