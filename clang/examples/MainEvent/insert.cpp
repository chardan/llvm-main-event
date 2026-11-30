#include <algorithm>
#include <forward_list>
#include <iterator>
#include <list>
#include <print>
#include <ranges>
#include <string>
#include <string_view>
#include <vector>

// Using an existing object:
//std::vector<std::string_view> args;
//const std::forward_list<std::string> args;
//
//int main(args)

// Using a type:

int main(const std::forward_list<std::string>)

{
 std::println("{} arguments (including the program name)", std::ranges::distance(args));

 std::ranges::for_each(args | std::views::drop(1),
                       [](const auto &arg) { std::println("{}", arg); });
}
