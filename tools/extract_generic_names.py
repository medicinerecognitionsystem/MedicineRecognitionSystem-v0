import json

# Load the JSON data
with open('drug-ndc.json', 'r') as file:
    data = json.load(file)

# Extract unique generic names
generic_names_set = set()
for result in data['results']:
    if 'generic_name' in result:
        generic_names_set.add(result['generic_name'])

# Write unique generic names to a text file
with open('ndc_generic-names.txt', 'w') as file:
    for name in generic_names_set:
        file.write(name.lower() + '\n')