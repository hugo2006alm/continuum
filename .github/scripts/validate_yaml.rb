# SPDX-License-Identifier: GPL-3.0-only
# Validate all repository YAML and the current workflows' security policy.
require "psych"

def validate_node(node, file)
  if node.is_a?(Psych::Nodes::Mapping)
    keys = node.children.each_slice(2).map(&:first)
    names = keys.map do |key|
      abort "#{file}: expected a scalar mapping key" unless key.is_a?(Psych::Nodes::Scalar)
      key.value
    end
    abort "#{file}: duplicate mapping key" unless names.uniq == names
  end
  (node.children || []).each { |child| validate_node(child, file) }
end

def validate_workflow(file, workflow)
  abort "#{file}: set minimal workflow permissions" unless workflow.fetch("permissions") == {}
  abort "#{file}: configure concurrency" unless workflow.fetch("concurrency").is_a?(Hash)
  events = [workflow["on"]].flatten.flat_map { |event| event.is_a?(Hash) ? event.keys : event }
  trusted = file == ".github/workflows/dco.yml"
  abort "#{file}: forbidden privileged PR event" if events.include?("pull_request_target") && !trusted

  workflow.fetch("jobs").each_value do |job|
    timeout = job.fetch("timeout-minutes")
    abort "#{file}: require a bounded timeout" unless timeout.is_a?(Integer) && timeout.between?(1, 15)
    permissions = job.fetch("permissions")
    if trusted
      expected = { "contents" => "read", "pull-requests" => "read", "statuses" => "write" }
      abort "#{file}: unexpected trusted workflow permissions" unless permissions == expected
    else
      if permissions.values.any? { |permission| !%w[read none].include?(permission) }
        abort "#{file}: validation workflow must be read-only"
      end
    end
    job.fetch("steps").each do |step|
      next unless step.key?("uses")

      action = step.fetch("uses")
      unless action.match?(/\A[\w.-]+\/[\w.-]+@(?:[0-9a-f]{40})\z/)
        abort "#{file}: pin every action to a full commit SHA"
      end
      next unless action.start_with?("actions/checkout@")

      options = step.fetch("with")
      abort "#{file}: disable credential persistence" unless options["persist-credentials"] == false
      if trusted && options["ref"] != '${{ github.sha }}'
        abort "#{file}: trusted workflow must check out the base commit"
      end
    end
  end
end

Dir.glob("**/*.{yml,yaml}", File::FNM_DOTMATCH).sort.each do |file|
  next if file.start_with?(".git/")

  ast = Psych.parse_stream(File.read(file))
  abort "#{file}: expected exactly one YAML document" unless ast.children.length == 1
  validate_node(ast, file)
  document = Psych.safe_load_file(file)
  # Psych uses YAML 1.1 and interprets an unquoted workflow on key as true.
  document["on"] ||= document.delete(true) if file.start_with?(".github/workflows/")
  validate_workflow(file, document) if file.start_with?(".github/workflows/")
end
puts "YAML and workflow security checks passed."
