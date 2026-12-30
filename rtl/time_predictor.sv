// All timestamps are synchronous sample indices, modulo 256.
// mode 0 = blind blend, 1 = qualified tag, 2 = held tag, 3 = timestamp.
module time_predictor (
    input wire clk, reset_n, tick, valid,
    input wire [1:0] tag,
    input wire [7:0] now_tick, acquisition,
    input wire stamp_valid,
    input wire [11:0] code,
    input wire signed [15:0] measured,
    input wire [8:0] prior_duty,
    output wire [1:0] selected, mode,
    output wire signed [15:0] estimate
);
    wire [1:0] legacy, legacy_mode;
    age_selector selector(clk, reset_n, tick, valid, tag, legacy, legacy_mode);
    reg [1:0] filled;
    reg [8:0] u2,u3,u4;
    reg signed [15:0] previous;
    reg [7:0] old_stamp, old_tick;
    reg [11:0] old_code;
    reg trusted;
    reg signed [20:0] residual;

    wire [7:0] age = now_tick - acquisition;
    wire [7:0] gap = acquisition - old_stamp;
    wire [7:0] elapsed = now_tick - old_tick;
    wire consecutive = trusted && elapsed == 1;
    wire usable = valid && stamp_valid && age >= 1 && age <= 3 &&
                  (!consecutive || (gap <= 3 && (gap != 0 || old_code == code)));
    assign mode = usable ? 2'd3 : legacy_mode;
    assign selected = usable ? age[1:0] : legacy_mode == 0 ? 2'd0 : legacy;

    // Remove the duty contribution over the actual acquisition interval.
    // On repeated conversions retain the last residual instead of a zero slope.
    wire signed [20:0] a = $signed({1'b0,u2});
    wire signed [20:0] b = $signed({1'b0,u3});
    wire signed [20:0] c = $signed({1'b0,u4});
    wire signed [20:0] slope = $signed(measured) - $signed(previous);
    wire signed [20:0] one_back = age == 1 ? a : age == 2 ? b : c;
    wire signed [20:0] pair = age == 1 ? a+b : b+c;
    wire signed [20:0] rate = !consecutive || gap == 1 ? slope-one_back :
                              gap == 0 ? residual :
                              gap == 2 ? (slope-pair) >>> 1 :
                              (slope-a-b-c) / 21'sd3;
    wire signed [20:0] d2 = slope+a-b;
    wire signed [20:0] d3 = (slope <<< 1)+a+b-(c <<< 1);
    wire signed [20:0] blend = ((d2 <<< 1)+d2+d3) >>> 2;
    wire signed [20:0] delta = selected == 0 ? blend : selected == 1 ? 0 :
                              selected == 2 ? (usable ? rate+a : d2) :
                              usable ? (rate <<< 1)+a+b : d3;
    wire signed [20:0] bounded = delta > 384 ? 21'sd384 :
                                delta < -384 ? -21'sd384 : delta;
    wire signed [20:0] projected = $signed(measured) + bounded;
    assign estimate = !valid || filled != 3 ? measured :
                      projected > 32767 ? 16'sh7fff :
                      projected < -32768 ? 16'sh8000 : projected[15:0];

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            filled <= 0; trusted <= 0; residual <= 0;
            u2 <= 0; u3 <= 0; u4 <= 0; previous <= 0;
            old_tick <= 0; old_stamp <= 0; old_code <= 0;
        end else if (tick) begin
            if (!valid) begin
                filled <= 0; trusted <= 0; residual <= 0;
                u2 <= 0; u3 <= 0; u4 <= 0; previous <= 0;
            end else begin
                trusted <= usable;
                old_stamp <= acquisition; old_tick <= now_tick; old_code <= code;
                previous <= measured;
                residual <= usable ? rate : 0;
                u2 <= prior_duty == 0 ? 9'd1 : prior_duty;
                u3 <= u2; u4 <= u3;
                if (filled != 3) filled <= filled + 1'b1;
            end
        end
    end
endmodule
