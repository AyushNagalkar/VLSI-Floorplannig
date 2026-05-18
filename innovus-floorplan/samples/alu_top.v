module alu_top (
  input  wire        clk,
  input  wire        rst_n,
  input  wire [31:0] a,
  input  wire [31:0] b,
  output reg  [31:0] sum
);

  wire [31:0] partial;
  wire        carry;

  assign {carry, partial} = a + b;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      sum <= 32'b0;
    else
      sum <= partial;
  end

endmodule
