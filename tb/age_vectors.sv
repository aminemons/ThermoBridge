module age_bench;
    reg clk=0, reset_n=0, tick, valid;
    reg [1:0] age;
    wire [1:0] selected, mode;
    integer fd, expected, expected_mode, count=0;
    age_selector dut(clk,reset_n,tick,valid,age,selected,mode);
    initial begin
        #1 clk=1; #1 clk=0; reset_n=1;
        fd=$fopen("vectors","r");
        while ($fscanf(fd,"%d %d %d %d %d",tick,valid,age,expected,expected_mode)==5) begin
            #1;
            if (tick && (selected !== expected || mode !== expected_mode))
                $fatal(1,"age mismatch at vector %d",count);
            clk=1; #1 clk=0;
            count=count+1;
        end
        if (count!=4096) $fatal(1,"incomplete vectors");
        $finish;
    end
endmodule
