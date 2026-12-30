// Age zero marks missing metadata, independent of ADC validity.
// mode 0 = fixed two, 1 = qualified tag, 2 = bounded hold.
module age_selector(
    input wire clk, reset_n, tick, valid,
    input wire [1:0] age,
    output wire [1:0] selected, mode
);
    reg [1:0] candidate, streak, missing;
    wire same = age == candidate;
    wire qualified = valid && age != 0 && same && streak >= 2;
    wire hold_age = valid && age == 0 && streak == 3 && missing < 3;
    assign selected = qualified ? age : hold_age ? candidate : 2'd2;
    assign mode = qualified ? 2'd1 : hold_age ? 2'd2 : 2'd0;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            candidate <= 0;
            streak <= 0;
            missing <= 0;
        end else if (tick) begin
            if (!valid || (age == 0 && !hold_age)) begin
                candidate <= 0;
                streak <= 0;
                missing <= 0;
            end else if (hold_age) begin
                missing <= missing + 1'b1;
            end else begin
                candidate <= age;
                streak <= !same ? 2'd1 : streak == 3 ? 2'd3 : streak + 1'b1;
                missing <= 0;
            end
        end
    end
endmodule
