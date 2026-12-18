module bench #(parameter integer DELAY=3);
    reg clk=0, reset_n=0, valid;
    reg signed [15:0] measured;
    reg [8:0] duty;
    wire signed [15:0] estimate;
    integer fd, expected, count=0;
    delay_predictor #(.DELAY(DELAY)) dut(clk,reset_n,1'b1,valid,measured,duty,estimate);
    initial begin
        #1 clk=1; #1 clk=0; reset_n=1;
        fd=$fopen("vectors","r");
        while ($fscanf(fd,"%d %d %d %d",measured,duty,valid,expected)==4) begin
            #1;
            if (estimate !== expected[15:0]) $fatal(1,"row %d got %d expected %d",count,estimate,expected);
            clk=1; #1 clk=0;
            count=count+1;
        end
        if (count != 1000) $fatal(1,"missing vectors");
        $finish;
    end
endmodule
