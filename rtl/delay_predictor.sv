// v8 experiment. Q6 control feedback only. No sensor or safety override.
module delay_predictor #(parameter integer DELAY = 3) (
    input wire clk, reset_n, tick, valid,
    input wire signed [15:0] measured,
    input wire [8:0] prior_duty,
    output wire signed [15:0] estimate
);
    reg signed [15:0] last;
    reg [8:0] u2, u3, u4;
    reg [1:0] filled;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            filled <= 0;
            last <= 0;
            u2 <= 0;
            u3 <= 0;
            u4 <= 0;
        end else if (tick) begin
            if (!valid) filled <= 0;
            else begin
                last <= measured;
                // At sample t, prior_duty is u[t-1]. Target t-1 uses u[t-2].
                u2 <= prior_duty == 0 ? 9'd1 : prior_duty;
                u3 <= u2;
                u4 <= u3;
                if (filled != 3) filled <= filled + 1'b1;
            end
        end
    end

    // Sign-extend before subtraction and doubling. Worst magnitude < 132000.
    wire signed [18:0] slope = $signed(measured) - $signed(last);
    wire signed [18:0] a = $signed({1'b0,u2});
    wire signed [18:0] b = $signed({1'b0,u3});
    wire signed [18:0] c = $signed({1'b0,u4});
    wire signed [18:0] delta = DELAY == 3 ? (slope <<< 1) + a + b - (c <<< 1) :
                               DELAY == 2 ? slope + a - b : 19'sd0;
    wire signed [18:0] bounded = delta > 384 ? 19'sd384 :
                                 delta < -384 ? -19'sd384 : delta;
    wire signed [18:0] projected = $signed(measured) + bounded;
    assign estimate = !valid || filled != 3 ? measured :
                      projected > 32767 ? 16'sh7fff :
                      projected < -32768 ? 16'sh8000 : projected[15:0];
endmodule
