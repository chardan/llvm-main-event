#include <algorithm>
#include <print>
#include <ranges>
#include <string>
#include <utility>
#include <vector>

struct ArgumentParser {
  std::vector<std::string> values;

  void operator()(int argc, char **argv) { values.assign(argv, argv + argc); }
} arguments;

int main(arguments) {
  std::println("{} arguments (including the program name)",
               std::ranges::distance(arguments.values));
  std::ranges::for_each(
      std::as_const(arguments.values) | std::views::drop(1),
      [](const auto &arg) { std::println("{}", arg); });
}
