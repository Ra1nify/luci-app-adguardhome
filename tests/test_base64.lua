-- Behaviour tests for luci.base64.  Run from the repository root:
--   lua tests/test_base64.lua
local base64 = assert(loadfile("luasrc/base64.lua"))()

assert(base64.decode("aGVsbG8=") == "hello", "decode hello")
assert(base64.decode("YQ==") == "a", "decode single char")
assert(base64.decode("YWI=") == "ab", "decode two chars")
assert(base64.decode("eyJmb28iOiJiYXIifQ==") == '{"foo":"bar"}', "decode json")
assert(base64.decode("aGVs\nbG8=") == "hello", "decode ignores whitespace")
assert(base64.decode("") == "", "decode empty")
assert(base64.decode(nil) == nil, "decode nil")

print("all base64 tests passed")
