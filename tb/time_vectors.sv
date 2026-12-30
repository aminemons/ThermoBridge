module time_bench;
    reg clk=0, reset_n=0, tick, valid, present;
    reg [1:0] tag;
    reg [7:0] now_tick, stamp;
    reg [11:0] code;
    reg signed [15:0] temp;
    reg [8:0] duty;
    wire [1:0] selected, mode;
    wire signed [15:0] estimate;
    integer fd, count=0, want_age, want_mode, want_temp;
    time_predictor dut(clk,reset_n,tick,valid,tag,now_tick,stamp,present,code,
                       temp,duty,selected,mode,estimate);
    initial begin
        #1 clk=1; #1 clk=0; reset_n=1;
        fd=$fopen("vectors","r");
        while ($fscanf(fd,"%d %d %d %d %d %d %d %d %d %d %d %d",
                tick,valid,tag,now_tick,stamp,present,code,temp,duty,
                want_age,want_mode,want_temp)==12) begin
            #1;
            if (tick && (selected !== want_age || mode !== want_mode || estimate !== want_temp))
                $fatal(1,"vector %d age/mode/Q6 %d %d %d expected %d %d %d",
                       count,selected,mode,estimate,want_age,want_mode,want_temp);
            clk=1; #1 clk=0;
            count=count+1;
        end
        if (count!=8192) $fatal(1,"incomplete vectors");
        $finish;
    end
endmodule
