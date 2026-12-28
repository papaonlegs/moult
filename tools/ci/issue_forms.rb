# Check our input, textarea and markdown forms against GitHub's documented schema.
require "uri"
require "yaml"

DIR = ".github/ISSUE_TEMPLATE"
FIELDS = {
  "bug" => %w[version system agent steps happened],
  "feature" => %w[goal today agent idea],
  "feedback" => %w[works doesnt_work],
}.freeze

def mapping(value, required, optional = [])
  raise "expected a mapping with #{required.join(', ')}" unless value.is_a?(Hash)
  missing = required - value.keys
  unknown = value.keys - required - optional
  raise "missing keys: #{missing.join(', ')}" unless missing.empty?
  raise "unknown keys: #{unknown.join(', ')}" unless unknown.empty?
end

def nonempty(value)
  raise "expected nonempty text" unless value.is_a?(String) && !value.strip.empty?
end

def load_form(path)
  # YAML parsers usually keep only the last value for a repeated key.
  nodes = [Psych.parse_file(path)]
  until nodes.empty?
    node = nodes.pop
    if node.is_a?(Psych::Nodes::Mapping)
      keys = node.children.each_slice(2).map { |key, _| key.value }
      raise "duplicate YAML keys" unless keys.uniq == keys
    end
    nodes.concat(node.children || [])
  end
  YAML.safe_load_file(path)
end

FIELDS.each do |name, expected|
  path = "#{DIR}/#{name}.yml"
  begin
    form = load_form(path)
    mapping(form, %w[name description body])
    nonempty(form["name"])
    nonempty(form["description"])
    raise "expected a nonempty body" unless form["body"].is_a?(Array) && !form["body"].empty?
    ids = form["body"].filter_map do |field|
      case field["type"]
      when "markdown"
        mapping(field, %w[type attributes])
        mapping(field["attributes"], %w[value])
        nonempty(field["attributes"]["value"])
        nil
      when "input", "textarea"
        mapping(field, %w[type id attributes], %w[validations])
        id = field["id"]
        raise "invalid field id: #{id.inspect}" unless id.is_a?(String) && /\A[\w-]+\z/.match?(id)
        mapping(field["attributes"], %w[label], %w[description placeholder value])
        field["attributes"].each_value { |value| nonempty(value) }
        if field.key?("validations")
          mapping(field["validations"], %w[required])
          raise "required must be boolean" unless [true, false].include?(field["validations"]["required"])
        end
        id
      else
        raise "unexpected field type: #{field['type'].inspect}"
      end
    end
    raise "field IDs must stay #{expected.join(', ')}" unless ids.sort == expected.sort
    puts "#{path}: passed"
  rescue StandardError => error
    abort "#{path}: #{error}"
  end
end

path = "#{DIR}/config.yml"
begin
  config = load_form(path)
  mapping(config, %w[blank_issues_enabled contact_links])
  raise "blank_issues_enabled must be boolean" unless [true, false].include?(config["blank_issues_enabled"])
  raise "expected contact links" unless config["contact_links"].is_a?(Array) && !config["contact_links"].empty?
  config["contact_links"].each do |link|
    mapping(link, %w[name url about])
    link.each_value { |value| nonempty(value) }
    url = URI.parse(link["url"])
    raise "expected an HTTPS contact link" unless url.is_a?(URI::HTTPS) && url.host
  end
  puts "#{path}: passed"
rescue StandardError => error
  abort "#{path}: #{error}"
end
