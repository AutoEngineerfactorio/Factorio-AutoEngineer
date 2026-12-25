-- A creative loader for the test copy only: fast enough for any belt, with one
-- filter per lane so two items can share a belt.
local loader = table.deepcopy(data.raw["loader-1x1"]["loader-1x1"])
loader.name = "ae-loader"
loader.speed = 0.5
loader.filter_count = 2
loader.per_lane_filters = true
loader.next_upgrade = nil
loader.minable = nil
data:extend{loader}
