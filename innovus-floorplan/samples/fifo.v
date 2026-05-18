module fifo (
  input  wire clk,
  input  wire rst_n,
  input  wire wr_en,
  input  wire rd_en,
  input  wire [7:0] din,
  output wire [7:0] dout,
  output wire full,
  output wire empty
);

  reg [7:0] mem [0:15];
  reg [3:0] wptr, rptr;

  assign full = 0;
  assign empty = 0;
  assign dout = mem[rptr];

endmodule
