    wire predictor_tick = control_tick && !(commit_pending && !adc_valid);
    wire predictor_valid = active_enable && !active_shutdown && !fault && adc_valid &&
                           adc_code != 0 && adc_code != {ADC_WIDTH{1'b1}} &&
                           active_adc_gain > 0 && calibrated_temp < active_limit;
    wire [1:0] selected_age, age_mode;
    wire signed [15:0] feedback_q6;
    time_predictor predictor (
        .clk(clk), .reset_n(reset_n), .tick(predictor_tick), .valid(predictor_valid),
        .tag(adc_age), .now_tick(sample_tick), .acquisition(adc_stamp),
        .stamp_valid(stamp_valid), .code(adc_code), .measured(calibrated_temp),
        .prior_duty(duty_q8), .selected(selected_age), .mode(age_mode), .estimate(feedback_q6)
    );
`ifndef SYNTHESIS
    integer age_file;
    initial age_file = $fopen("age_feedback.txt","w");
    always @(posedge clk)
        if (reset_n && control_tick && adc_valid)
            $fdisplay(age_file,"%0d %0d %0d %0d %0d %0d %0d",
                      adc_age,selected_age,age_mode,sample_tick,adc_stamp,stamp_valid,feedback_q6);
`endif
