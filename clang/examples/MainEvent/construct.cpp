#include <algorithm>
#include <print>
#include <ranges>
#include <string>
#include <vector>

int main(const std::vector<std::string> args) {
  std::println("{} arguments (including the program name)",
               std::ranges::distance(args));
  std::ranges::for_each(args | std::views::drop(1),
                        [](const auto &arg) { std::println("{}", arg); });
}
