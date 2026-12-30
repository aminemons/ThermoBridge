// Directed test of raw protection while the predictor has live history.
module fault_bench;
    reg clk=0, reset_n=0, wr=0, valid=1;
    reg [7:0] addr;
    reg [31:0] data_in;
    reg [11:0] code=1500;
    wire [4:0] cause;
    wire [8:0] duty;
    wire pwm, accepted;
    always #5 clk = !clk;
`ifdef TIME_TEST
    reg [7:0] sample_tick=0;
    always @(posedge accepted) sample_tick <= sample_tick+1'b1;
`endif
    thermobridge_top #(.CONTROL_DIV(16)) dut (
`ifdef AGE_TEST
        .adc_age(2'd3),
`endif
`ifdef TIME_TEST
        .adc_age(2'd0), .sample_tick(sample_tick), .adc_stamp(sample_tick-8'd3),
        .stamp_valid(1'b1),
`endif
        .clk(clk),.reset_n(reset_n),.adc_code(code),.adc_valid(valid),
        .cfg_valid(wr),.cfg_write(wr),.cfg_addr(addr),.cfg_wdata(data_in),
        .fault_cause(cause),.duty_q8(duty),.pwm_out(pwm),.sample_accepted(accepted)
    );
    task write(input [7:0] a,input [31:0] v);
        begin
            @(negedge clk); addr=a; data_in=v; wr=1;
            @(negedge clk); wr=0;
        end
    endtask
    always @(negedge clk)
        if (reset_n && cause != 0 && pwm !== 0)
            $fatal(1,"PWM active with fault");

    task trip(input [11:0] value, input [4:0] expected);
        begin
            reset_n=0; valid=1; code=1500;
            repeat(2) @(negedge clk);
            reset_n=1;
            write(0,1); write(4,3200); write(16,1152); write(24,2000); write(52,1);
            repeat(6) @(posedge accepted);
            @(negedge clk);
            if (dut.predictor.filled !== 3 || duty !== 256 || cause !== 0)
                $fatal(1,"failed to establish active feedback");
`ifdef AGE_TEST
            if (dut.age_mode !== 1 || dut.selected_age !== 3)
                $fatal(1,"age not qualified");
`endif
`ifdef TIME_TEST
            if (dut.age_mode !== 3 || dut.selected_age !== 3)
                $fatal(1,"timestamp not used");
`endif
            // Exercise both correction limits before tripping on raw data.
            code=900;
            #1 if (dut.feedback_q6 !== 516) $fatal(1,"negative limit");
            @(posedge accepted); @(negedge clk);
            code=1500;
            #1 if (dut.feedback_q6 !== 1884) $fatal(1,"positive limit");
            @(posedge accepted); @(negedge clk);
            code=value;
            valid=(expected!=4);
            repeat(55) @(negedge clk);
            if (cause !== expected || duty !== 0 || pwm !== 0 || dut.predictor.filled !== 0)
                $fatal(1,"fault %d expected %d",cause,expected);
`ifdef AGE_TEST
            if (dut.selector.streak !== 0 || dut.predictor_three.filled !== 0)
                $fatal(1,"history survived trip");
`endif
`ifdef TIME_TEST
            if (dut.predictor.trusted !== 0 || dut.predictor.residual !== 0)
                $fatal(1,"timestamp history survived trip");
`endif
            write(8'h24,32'h5442_c1ea);
            if (cause !== expected) $fatal(1,"cleared with invalid input");
            valid=1; code=1500;
            write(8'h24,32'h5442_c1eb);
            if (cause !== expected) $fatal(1,"cleared with wrong key");
            write(8'h24,32'h5442_c1ea);
            if (cause !== 0 || dut.predictor.filled !== 0)
                $fatal(1,"failed safe clear");
            repeat(3) begin
                code=code+10;
                #1 if (dut.feedback_q6 !== code) $fatal(1,"stale history");
                @(posedge accepted); @(negedge clk);
            end
            if (dut.predictor.filled !== 3 || duty !== 256 || cause !== 0)
                $fatal(1,"failed re-prime");
        end
    endtask
    initial begin
        trip(0,16);
        trip(4095,16);
        trip(2000,1);
        trip(1500,4);
        $finish;
    end
    initial #20000 $fatal(1,"timeout");
endmodule
