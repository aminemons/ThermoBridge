    wire predictor_tick = control_tick && !(commit_pending && !adc_valid);
    wire predictor_valid = active_enable && !active_shutdown && !fault && adc_valid &&
                           adc_code != 0 && adc_code != {ADC_WIDTH{1'b1}} &&
                           active_adc_gain > 0 && calibrated_temp < active_limit;
    wire [1:0] selected_age, age_mode;
    wire signed [15:0] two_q6, three_q6;
    age_selector selector (
        .clk(clk), .reset_n(reset_n), .tick(predictor_tick), .valid(predictor_valid),
        .age(adc_age), .selected(selected_age), .mode(age_mode)
    );
    delay_predictor #(.DELAY(2)) predictor (
        .clk(clk), .reset_n(reset_n), .tick(predictor_tick), .valid(predictor_valid),
        .measured(calibrated_temp), .prior_duty(duty_q8), .estimate(two_q6)
    );
    delay_predictor #(.DELAY(3)) predictor_three (
        .clk(clk), .reset_n(reset_n), .tick(predictor_tick), .valid(predictor_valid),
        .measured(calibrated_temp), .prior_duty(duty_q8), .estimate(three_q6)
    );
    wire signed [15:0] feedback_q6 = selected_age == 1 ? calibrated_temp :
                                    selected_age == 3 ? three_q6 : two_q6;
`ifndef SYNTHESIS
    integer age_file;
    initial age_file = $fopen("age_feedback.txt","w");
    always @(posedge clk)
        if (reset_n && control_tick && adc_valid)
            $fdisplay(age_file,"%0d %0d %0d %0d",adc_age,selected_age,age_mode,feedback_q6);
`endif
