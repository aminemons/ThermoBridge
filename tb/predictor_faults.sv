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
    thermobridge_top #(.CONTROL_DIV(16)) dut (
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
            code=value;
            valid=(expected!=4);
            repeat(55) @(negedge clk);
            if (cause !== expected || duty !== 0 || pwm !== 0 || dut.predictor.filled !== 0)
                $fatal(1,"fault %d expected %d",cause,expected);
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
