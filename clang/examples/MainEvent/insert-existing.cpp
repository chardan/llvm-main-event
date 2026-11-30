#include <algorithm>
#include <forward_list>
#include <print>
#include <ranges>
#include <string>
#include <utility>

namespace app {
std::forward_list<std::string> arguments;
}

int main(app::arguments) {
  std::println("{} arguments (including the program name)",
               std::ranges::distance(app::arguments));
  std::ranges::for_each(
      std::as_const(app::arguments) | std::views::drop(1),
      [](const auto &arg) { std::println("{}", arg); });
}
